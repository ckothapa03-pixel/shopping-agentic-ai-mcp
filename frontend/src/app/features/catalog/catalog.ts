import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api, Catalog, errorMessage } from '../../core/api';
import { ProductCard } from '../../shared/product-card';
import { Store } from '../../core/store';
@Component({
  imports: [RouterLink, FormsModule, ProductCard],
  templateUrl: './catalog-page.html',
})
export class CatalogPage {
  api = inject(Api);
  route = inject(ActivatedRoute);
  router = inject(Router);
  store = inject(Store);
  loading = signal(true);
  error = signal('');
  result = signal<Catalog | null>(null);
  facets = this.store.facets;
  skeleton = Array.from({ length: 8 }, (_, i) => i);
  pageSize = 16;
  offset = 0;
  q = '';
  category = '';
  brand = '';
  minPrice: number | null = null;
  maxPrice: number | null = null;
  rating: number | null = null;
  stock = false;
  sort = 'relevance';
  private requestId = 0;
  constructor() {
    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((p) => {
      this.q = p.get('q') ?? '';
      this.category = p.get('category') ?? '';
      this.brand = p.get('brand') ?? '';
      this.minPrice = this.num(p.get('min_price'));
      this.maxPrice = this.num(p.get('max_price'));
      this.rating = this.num(p.get('min_rating'));
      this.stock = p.get('in_stock') === 'true';
      this.sort = p.get('sort_by') ?? 'relevance';
      this.offset = Math.max(
        0,
        Math.floor((this.num(p.get('offset')) ?? 0) / this.pageSize) *
          this.pageSize,
      );
      void this.load();
    });
  }
  num(v: string | null) {
    if (v === null || v === '') return null;
    const n = Number(v);
    return Number.isFinite(n) && n >= 0 ? n : null;
  }
  params() {
    return {
      q: this.q.trim() || null,
      category: this.category || null,
      brand: this.brand || null,
      min_price: this.minPrice,
      max_price: this.maxPrice,
      min_rating: this.rating,
      in_stock: this.stock || null,
      sort_by: this.sort === 'relevance' ? null : this.sort,
      offset: this.offset || null,
    };
  }
  async load() {
    const id = ++this.requestId;
    this.loading.set(true);
    this.error.set('');
    try {
      const r = await this.api.get<Catalog>('/catalog', {
        ...this.params(),
        limit: this.pageSize,
      });
      if (id === this.requestId) this.result.set(r);
    } catch (e) {
      if (id === this.requestId) this.error.set(errorMessage(e));
    } finally {
      if (id === this.requestId) this.loading.set(false);
    }
  }
  apply() {
    if (
      this.minPrice !== null &&
      this.maxPrice !== null &&
      this.minPrice > this.maxPrice
    ) {
      this.error.set('Minimum price must be lower than maximum price.');
      return;
    }
    this.offset = 0;
    void this.router.navigate(['/catalog'], { queryParams: this.params() });
  }
  reset() {
    void this.router.navigate(['/catalog']);
  }
  pageBy(delta: number) {
    this.offset = Math.max(0, this.offset + delta * this.pageSize);
    void this.router.navigate(['/catalog'], { queryParams: this.params() });
  }
  pages() {
    return Math.ceil((this.result()?.total ?? 0) / this.pageSize);
  }
}
