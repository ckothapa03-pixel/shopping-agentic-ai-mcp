import { Component, inject, output, signal } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { Api } from '../../core/api';
interface Offer {
  code: string;
  discount_percent: number;
  min_order_value: string;
  max_discount: string;
  valid_until: string;
}
@Component({
  selector: 'sw-coupon-offers',
  imports: [CurrencyPipe],
  templateUrl: './coupon-offers.html',
})
export class CouponOffers {
  readonly chosen = output<string>();
  readonly offers = signal<Offer[]>([]);
  readonly loading = signal(false);
  readonly opened = signal(false);
  readonly failed = signal(false);
  private readonly api = inject(Api);
  async toggle() {
    this.opened.update((value) => !value);
    if (!this.opened() || this.loading()) return;
    this.loading.set(true);
    this.failed.set(false);
    try {
      this.offers.set(await this.api.get<Offer[]>('/coupons'));
    } catch {
      this.failed.set(true);
    } finally {
      this.loading.set(false);
    }
  }
}
