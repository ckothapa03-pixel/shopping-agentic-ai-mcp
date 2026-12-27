import { Injectable, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { Router } from '@angular/router';
import { Account, Api, CartLine, Product, Facets, errorMessage } from './api';
interface GuestSelection {
  merge_id: string;
  items: {
    product_id: number;
    quantity: number;
  }[];
  wishlist: number[];
  owner?: string;
}
const GUEST_KEY = 'shopwise-v3-guest';
function blankGuest(): GuestSelection {
  return { merge_id: crypto.randomUUID(), items: [], wishlist: [] };
}
function readGuest(): GuestSelection {
  try {
    const g = JSON.parse(sessionStorage.getItem(GUEST_KEY) ?? 'null');
    if (
      g &&
      typeof g.merge_id === 'string' &&
      /^[a-zA-Z0-9_-]{20,80}$/.test(g.merge_id) &&
      Array.isArray(g.items) &&
      g.items.length <= 40 &&
      g.items.every(
        (x: any) =>
          Number.isSafeInteger(x.product_id) &&
          x.product_id > 0 &&
          Number.isInteger(x.quantity) &&
          x.quantity > 0 &&
          x.quantity <= 1000,
      ) &&
      new Set(g.items.map((x: any) => x.product_id)).size === g.items.length &&
      Array.isArray(g.wishlist) &&
      g.wishlist.length <= 40 &&
      g.wishlist.every((id: any) => Number.isSafeInteger(id) && id > 0) &&
      new Set(g.wishlist).size === g.wishlist.length &&
      (g.owner === undefined || typeof g.owner === 'string')
    )
      return g;
  } catch {}
  return blankGuest();
}
@Injectable({ providedIn: 'root' })
export class Store {
  private api = inject(Api);
  private router = inject(Router);
  readonly account = signal<Account | null>(null);
  readonly authReady = signal(false);
  readonly cart = signal<CartLine[]>([]);
  readonly wishlist = signal<Product[]>([]);
  readonly compare = signal<Product[]>([]);
  readonly notice = signal<{
    text: string;
    error: boolean;
  } | null>(null);
  readonly busy = signal(false);
  readonly media = signal<Record<string, string>>({});
  readonly facets = signal<Facets>({
    categories: [],
    brands: [],
    price_bounds: null,
  });
  readonly cartCount = computed(() =>
    this.cart().reduce((n, l) => n + l.quantity, 0),
  );
  readonly subtotal = computed(() =>
    this.cart().reduce((n, l) => n + (l.product?.price ?? 0) * l.quantity, 0),
  );
  private timer: ReturnType<typeof setTimeout> | undefined;
  private epoch = 0;
  private guest = readGuest();
  readonly pendingMerge = signal(false);
  private persist() {
    try {
      sessionStorage.setItem(GUEST_KEY, JSON.stringify(this.guest));
    } catch {
      this.toast(
        'Guest selections can only be kept until you reload this page.',
        true,
      );
    }
  }
  private hasGuest() {
    return this.guest.items.length > 0 || this.guest.wishlist.length > 0;
  }
  private async loadGuest(e = this.epoch) {
    if (this.guest.owner) return;
    const ids = [
      ...new Set([
        ...this.guest.items.map((x) => x.product_id),
        ...this.guest.wishlist,
      ]),
    ];
    const rows = await Promise.all(
      ids.map(async (id) => {
        try {
          return await this.api.get<Product>('/catalog/' + id);
        } catch {
          return null;
        }
      }),
    );
    if (e !== this.epoch || this.account()) return;
    const map = new Map(
      rows.filter((x): x is Product => x !== null).map((p) => [p.id, p]),
    );
    this.cart.set(
      this.guest.items.map((x) => ({
        ...x,
        product: map.get(x.product_id) ?? null,
      })),
    );
    this.wishlist.set(
      this.guest.wishlist
        .map((id) => map.get(id))
        .filter((p): p is Product => !!p),
    );
  }
  private async mergeGuest(e = this.epoch) {
    const account = this.account();
    this.pendingMerge.set(false);
    if (
      !account ||
      !this.hasGuest() ||
      (this.guest.owner && this.guest.owner !== account.user_id)
    )
      return;
    this.guest.owner = account.user_id;
    this.persist();
    try {
      const { merge_id, items, wishlist } = this.guest;
      const merged = await this.api.request<{
        cart: CartLine[];
        wishlist: Product[];
        adjustments: number;
      }>('POST', '/cart/merge', { merge_id, items, wishlist });
      if (e !== this.epoch) return;
      this.cart.set(merged.cart);
      this.wishlist.set(merged.wishlist);
      this.guest = blankGuest();
      this.persist();
      if (merged.adjustments)
        this.toast(
          'Guest selections merged. Some items were adjusted for availability.',
          true,
        );
      else this.toast('Guest cart and wishlist merged.');
    } catch {
      if (e === this.epoch) {
        this.pendingMerge.set(true);
        this.toast(
          'Guest selections could not be merged. Retry from your cart.',
          true,
        );
      }
    }
  }
  async retryMerge() {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      await this.mergeGuest();
    } finally {
      this.busy.set(false);
    }
  }
  discardPending() {
    if (
      !this.pendingMerge() ||
      !window.confirm('Discard the saved guest selections?')
    )
      return;
    this.guest = blankGuest();
    this.persist();
    this.pendingMerge.set(false);
  }
  readonly initialized: Promise<void>;
  constructor() {
    this.initialized = this.refreshSession();
    void this.loadMedia();
    void this.loadFacets();
  }
  async loadFacets() {
    try {
      this.facets.set(await this.api.get<Facets>('/catalog/facets'));
    } catch {
      /* catalog can still be searched */
    }
  }
  async loadMedia() {
    try {
      const response = await fetch('/media/manifest.json');
      if (response.ok) {
        const m = await response.json();
        this.media.set(m);
      }
    } catch {
      /* photos optional */
    }
  }
  mediaFor(key: string): string | null {
    const m = this.media()[key];
    return typeof m === 'string' && /^\/media\/[A-Za-z0-9_.-]+$/.test(m)
      ? m
      : null;
  }
  imageFor(p: Product): string | null {
    const source = this.mediaFor(String(p.id));
    return source?.startsWith("/media/matched-product-" + p.id + ".") ? source : null;
  }
  illustrationFor(p: Product): string | null {
    const source = this.mediaFor("illustration:" + String(p.id));
    return source === "/media/type-" + p.id + ".svg" ? source : null;
  }
  toast(text: string, error = false) {
    this.notice.set({ text, error });
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.notice.set(null), 5000);
  }
  private clearPrivate() {
    this.account.set(null);
    this.cart.set([]);
    this.wishlist.set([]);
    this.pendingMerge.set(false);
  }
  async refreshSession() {
    const e = ++this.epoch;
    try {
      const a = await this.api.get<Account>('/account');
      if (e !== this.epoch) return;
      this.account.set(a);
      await this.refreshPrivate(e);
      await this.mergeGuest(e);
    } catch (x) {
      if (e === this.epoch) {
        this.clearPrivate();
        if (!(x instanceof HttpErrorResponse && x.status === 401))
          this.toast(errorMessage(x), true);
        await this.loadGuest(e);
      }
    } finally {
      if (e === this.epoch) this.authReady.set(true);
    }
  }
  private async refreshPrivate(e = this.epoch) {
    const [cart, wishlist] = await Promise.all([
      this.api.get<CartLine[]>('/cart'),
      this.api.get<Product[]>('/wishlist'),
    ]);
    if (e === this.epoch) {
      this.cart.set(cart);
      this.wishlist.set(wishlist);
    }
  }
  private async loginVia(path: string, body: object) {
    const e = ++this.epoch;
    this.busy.set(true);
    try {
      const a = await this.api.request<Account>('POST', path, body);
      if (e !== this.epoch) return;
      this.clearPrivate();
      this.account.set(a);
      this.authReady.set(true);
      try {
        await this.refreshPrivate(e);
      } catch (x) {
        this.toast(errorMessage(x), true);
      }
      await this.mergeGuest(e);
    } finally {
      this.busy.set(false);
    }
  }
  async signIn(email: string, password: string) {
    await this.loginVia('/auth/login', { email, password });
  }
  async signInOtp(email: string, otp_code: string) {
    await this.loginVia('/auth/otp/confirm', { email, otp_code });
  }
  async signOut() {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      await this.api.request('POST', '/auth/logout');
      ++this.epoch;
      this.clearPrivate();
      this.compare.set([]);
      await this.loadGuest();
      this.toast('Signed out.');
      await this.router.navigate(['/']);
    } catch (e) {
      this.handle(e);
    } finally {
      this.busy.set(false);
    }
  }
  requireAccount(): boolean {
    if (this.account()) return true;
    if (!this.authReady()) return false;
    this.toast('Sign in to continue shopping.');
    void this.router.navigate(['/login'], {
      queryParams: { next: this.router.url },
    });
    return false;
  }
  handle(error: unknown) {
    if (error instanceof HttpErrorResponse && error.status === 401) {
      ++this.epoch;
      this.clearPrivate();
      void this.loadGuest();
      void this.router.navigate(['/login'], {
        queryParams: { next: this.router.url },
      });
    }
    this.toast(errorMessage(error), true);
  }
  private guestEditable() {
    if (!this.authReady() || this.busy()) return false;
    if (this.guest.owner) {
      this.toast(
        'A previous guest cart is waiting to merge. Sign in to its account to restore it.',
        true,
      );
      return false;
    }
    return true;
  }
  async quantity(id: number, quantity: number) {
    if (!this.authReady() || this.busy()) return;
    const a = this.account();
    if (!a && !this.guestEditable()) return;
    this.busy.set(true);
    const e = this.epoch;
    try {
      if (a) {
        const rows =
          quantity <= 0
            ? await this.api.request<CartLine[]>('DELETE', '/cart/' + id)
            : await this.api.request<CartLine[]>('PUT', '/cart/' + id, {
                quantity,
              });
        if (e === this.epoch) this.cart.set(rows);
      } else {
        const product =
          quantity > 0 ? await this.api.get<Product>('/catalog/' + id) : null;
        if (e !== this.epoch) return;
        if (product && (quantity > product.stock || quantity > 1000)) {
          this.toast('Available stock limit reached.', true);
          return;
        }
        const next = this.guest.items.filter((x) => x.product_id !== id);
        if (quantity > 0) {
          if (next.length >= 40) {
            this.toast(
              'Guest cart supports up to 40 different products.',
              true,
            );
            return;
          }
          next.push({ product_id: id, quantity });
        }
        this.guest.items = next;
        this.persist();
        const rows = this.cart().filter((x) => x.product_id !== id);
        if (quantity > 0) rows.push({ product_id: id, quantity, product });
        this.cart.set(rows);
      }
    } catch (x) {
      this.handle(x);
    } finally {
      this.busy.set(false);
    }
  }
  async add(p: Product) {
    const existing =
      this.cart().find((x) => x.product_id === p.id)?.quantity ?? 0;
    if (existing >= p.stock) {
      this.toast('Available stock limit reached.', true);
      return;
    }
    await this.quantity(p.id, existing + 1);
  }
  async clearCart() {
    if (!this.authReady() || this.busy()) return;
    if (!this.account()) {
      if (!this.guestEditable()) return;
      this.guest.items = [];
      this.persist();
      this.cart.set([]);
      return;
    }
    this.busy.set(true);
    const e = this.epoch;
    try {
      const rows = await this.api.request<CartLine[]>('DELETE', '/cart');
      if (e === this.epoch) this.cart.set(rows);
    } catch (x) {
      this.handle(x);
    } finally {
      this.busy.set(false);
    }
  }
  async toggleWishlist(p: Product) {
    if (!this.authReady() || this.busy()) return;
    if (!this.account()) {
      if (!this.guestEditable()) return;
      if (this.guest.wishlist.includes(p.id)) {
        this.guest.wishlist = this.guest.wishlist.filter((id) => id !== p.id);
        this.wishlist.update((items) => items.filter((x) => x.id !== p.id));
      } else {
        if (this.guest.wishlist.length >= 40) {
          this.toast('Guest wishlist supports up to 40 products.', true);
          return;
        }
        this.guest.wishlist.push(p.id);
        this.wishlist.update((items) => [...items, p]);
      }
      this.persist();
      return;
    }
    this.busy.set(true);
    const e = this.epoch;
    try {
      const items = await this.api.request<Product[]>(
        'PUT',
        '/wishlist/' + p.id,
        { saved: !this.saved(p.id) },
      );
      if (e === this.epoch) this.wishlist.set(items);
    } catch (x) {
      this.handle(x);
    } finally {
      this.busy.set(false);
    }
  }
  saved(id: number) {
    return this.wishlist().some((x) => x.id === id);
  }
  compared(id: number) {
    return this.compare().some((x) => x.id === id);
  }
  toggleCompare(p: Product) {
    if (this.compared(p.id))
      this.compare.update((a) => a.filter((x) => x.id !== p.id));
    else if (this.compare().length >= 4)
      this.toast('Compare up to four products.', true);
    else this.compare.update((a) => [...a, p]);
  }
  async afterOrder() {
    this.cart.set(await this.api.get<CartLine[]>('/cart'));
  }
  expireSession() {
    ++this.epoch;
    this.clearPrivate();
  }
}
