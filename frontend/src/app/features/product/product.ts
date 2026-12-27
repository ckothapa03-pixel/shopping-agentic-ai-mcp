import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { CurrencyPipe, DecimalPipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api, Product, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
import { ProductReviews } from './product-reviews';
import { Photo } from '../../shared/photo';
import { ProductCard } from '../../shared/product-card';
@Component({
  imports: [
    RouterLink,
    CurrencyPipe,
    DecimalPipe,
    Photo,
    ProductCard,
    ProductReviews,
  ],
  templateUrl: './product-page.html',
})
export class ProductPage {
  api = inject(Api);
  route = inject(ActivatedRoute);
  store = inject(Store);
  product = signal<Product | null>(null);
  similar = signal<Product[]>([]);
  error = signal('');
  loading = signal(true);
  private generation = 0;
  constructor() {
    this.route.paramMap
      .pipe(takeUntilDestroyed())
      .subscribe((p) => void this.load(Number(p.get('id'))));
  }
  updateRating(summary: {rating_avg: number; rating_count: number}) {
    this.product.update(p => p ? {...p, ...summary} : p);
  }
  quantity(id: number) {
    return this.store.cart().find((x) => x.product_id === id)?.quantity ?? 0;
  }
  async load(id: number) {
    const g = ++this.generation;
    this.loading.set(true);
    this.error.set('');
    this.similar.set([]);
    try {
      const product = await this.api.get<Product>('/catalog/' + id);
      if (g !== this.generation) return;
      this.product.set(product);
      this.api
        .get<Product[]>('/catalog/' + id + '/similar')
        .then((v) => {
          if (g === this.generation) this.similar.set(v);
        })
        .catch(() => {});
    } catch (e) {
      if (g === this.generation) this.error.set(errorMessage(e));
    } finally {
      if (g === this.generation) this.loading.set(false);
    }
  }
}
