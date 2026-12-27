import { Component, inject, signal } from '@angular/core';
import { CurrencyPipe, DatePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api, Order, OrderDetail, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
@Component({
  imports: [RouterLink, FormsModule, CurrencyPipe, DatePipe],
  templateUrl: './orders-page.html',
})
export class OrdersPage {
  api = inject(Api);
  items = signal<Order[]>([]);
  loading = signal(true);
  error = signal('');
  status = '';
  offset = 0;
  limit = 12;
  private g = 0;
  constructor() {
    void this.load();
  }
  async load() {
    const g = ++this.g;
    this.loading.set(true);
    this.error.set('');
    try {
      const list = await this.api.get<Order[]>('/orders', {
        status: this.status || null,
        offset: this.offset,
        limit: this.limit,
      });
      if (g === this.g) this.items.set(list);
    } catch (e) {
      if (g === this.g) this.error.set(errorMessage(e));
    } finally {
      if (g === this.g) this.loading.set(false);
    }
  }
  page(delta: number) {
    this.offset = Math.max(0, this.offset + delta * this.limit);
    void this.load();
  }
}
@Component({
  imports: [RouterLink, CurrencyPipe, DatePipe],
  templateUrl: './order-detail-page.html',
})
export class OrderDetailPage {
  api = inject(Api);
  store = inject(Store);
  route = inject(ActivatedRoute);
  detail = signal<OrderDetail | null>(null);
  loading = signal(true);
  error = signal('');
  busy = signal(false);
  private gen = 0;
  constructor() {
    this.route.paramMap
      .pipe(takeUntilDestroyed())
      .subscribe((p) => void this.load(Number(p.get('id'))));
  }
  async load(id: number) {
    const g = ++this.gen;
    this.loading.set(true);
    this.error.set('');
    try {
      const d = await this.api.get<OrderDetail>('/orders/' + id);
      if (g === this.gen) this.detail.set(d);
    } catch (e) {
      if (g === this.gen) this.error.set(errorMessage(e));
    } finally {
      if (g === this.gen) this.loading.set(false);
    }
  }
  async cancel(id: number) {
    if (
      this.busy() ||
      !window.confirm('Cancel this order? This cannot be undone.')
    )
      return;
    this.busy.set(true);
    try {
      await this.api.request<Order>('POST', '/orders/' + id + '/cancel');
      this.store.toast('Order cancelled.');
      await this.load(id);
    } catch (e) {
      this.store.handle(e);
    } finally {
      this.busy.set(false);
    }
  }
}
