import { Component, inject, signal } from '@angular/core';
import { RouterLink, Router } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { CurrencyPipe, DatePipe } from '@angular/common';
import {
  Api,
  Address,
  Quote,
  Confirmation,
  errorMessage,
} from '../../core/api';
import { Store } from '../../core/store';
import { CouponOffers } from './coupon-offers';
@Component({
  imports: [RouterLink, FormsModule, CurrencyPipe, DatePipe, CouponOffers],
  templateUrl: './checkout-page.html',
})
export class CheckoutPage {
  api = inject(Api);
  store = inject(Store);
  router = inject(Router);
  addresses = signal<Address[]>([]);
  quote = signal<Quote | null>(null);
  loading = signal(true);
  busy = signal(false);
  error = signal('');
  addressId: number | null = null;
  coupon = '';
  private reviewGeneration = 0;
  constructor() {
    void this.load();
  }
  async load() {
    try {
      const a = await this.api.get<Address[]>('/addresses');
      this.addresses.set(a);
      this.addressId = (a.find((x) => x.is_default) ?? a[0])?.id ?? null;
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.loading.set(false);
    }
  }
  invalidate() {
    this.reviewGeneration++;
    this.quote.set(null);
    this.error.set('');
  }
  async review() {
    if (this.busy() || !this.addressId) return;
    this.busy.set(true);
    this.error.set('');
    this.quote.set(null);
    const g = ++this.reviewGeneration;
    try {
      const q = await this.api.request<Quote>('POST', '/checkout/review', {
        address_id: this.addressId,
        coupon_code: this.coupon.trim() || null,
      });
      if (g === this.reviewGeneration) this.quote.set(q);
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
    }
  }
  async confirm() {
    const q = this.quote();
    if (!q || this.busy()) return;
    if (q.expires_at <= Date.now() / 1000) {
      this.invalidate();
      this.error.set('Checkout review expired. Please review again.');
      return;
    }
    this.busy.set(true);
    this.error.set('');
    try {
      const confirmed = await this.api.request<Confirmation>(
        'POST',
        '/checkout/confirm',
        { token: q.token },
      );
      try {
        await this.store.afterOrder();
      } catch {
        /* successful order must not be retried with a new token */
        this.store.cart.set([]);
      }
      this.store.toast(
        'Order #' + confirmed.order_id + ' placed successfully.',
      );
      await this.router.navigate(['/orders', confirmed.order_id]);
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
    }
  }
}
