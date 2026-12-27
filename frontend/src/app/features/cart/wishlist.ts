import { Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Store } from '../../core/store';
import { ProductCard } from '../../shared/product-card';
@Component({
  imports: [RouterLink, ProductCard],
  templateUrl: './wishlist-page.html',
})
export class WishlistPage {
  store = inject(Store);
}
