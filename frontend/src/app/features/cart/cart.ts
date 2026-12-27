import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CurrencyPipe } from '@angular/common';
import { Store } from '../../core/store';
import { Photo } from '../../shared/photo';
@Component({
  imports: [RouterLink, CurrencyPipe, Photo],
  templateUrl: './cart-page.html',
})
export class CartPage {
  store = inject(Store);
  clear() {
    if (window.confirm('Remove all items from your cart?'))
      void this.store.clearCart();
  }
}
