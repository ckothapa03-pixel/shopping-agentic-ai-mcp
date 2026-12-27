import { Component, input, inject } from '@angular/core';
import { CurrencyPipe, DecimalPipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { Product } from '../core/api';
import { Store } from '../core/store';
import { Photo } from './photo';
@Component({
  selector: 'sw-product',
  imports: [CurrencyPipe, DecimalPipe, RouterLink, Photo],
  templateUrl: './product-card.html',
})
export class ProductCard {
  product = input.required<Product>();
  store = inject(Store);
  discount = () => {
    const p = this.product();
    return p.mrp > 0 && p.price < p.mrp
      ? Math.floor(((p.mrp - p.price) * 100) / p.mrp)
      : 0;
  };
  quantity = () =>
    this.store.cart().find((l) => l.product_id === this.product().id)
      ?.quantity ?? 0;
}
