import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Catalog, Product, errorMessage } from '../../core/api';
import { ProductCard } from '../../shared/product-card';
import { Store } from '../../core/store';
@Component({
  imports: [RouterLink, ProductCard],
  templateUrl: './home-page.html',
})
export class HomePage {
  api = inject(Api);
  store = inject(Store);
  loading = signal(true);
  error = signal('');
  products = signal<Product[]>([]);
  skeleton = Array.from({ length: 5 }, (_, i) => i);
  budgets = [
    { value: 500, label: '₹500' },
    { value: 1000, label: '₹1,000' },
    { value: 2500, label: '₹2,500' },
    { value: 5000, label: '₹5,000' },
  ];
  savings(p: Product) {
    return p.mrp > 0 && p.price < p.mrp
      ? Math.floor((100 * (p.mrp - p.price)) / p.mrp)
      : 0;
  }
  deals = computed(() =>
    this.products()
      .filter((p) => this.savings(p) > 0)
      .sort((a, b) => this.savings(b) - this.savings(a))
      .slice(0, 5),
  );
  popular = computed(() => {
    const ids = new Set(this.deals().map((p) => p.id));
    return this.products()
      .filter((p) => !ids.has(p.id))
      .slice(0, 10);
  });
  constructor() {
    void this.load();
  }
  async load() {
    this.loading.set(true);
    this.error.set('');
    try {
      const r = await this.api.get<Catalog>('/catalog', {
        limit: 40,
        in_stock: true,
        sort_by: 'highest_rated',
      });
      this.products.set(r.items);
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.loading.set(false);
    }
  }
  private categoryAssets: Record<string, string> = {
    Audio: 'headphones.svg',
    'Cables & Chargers': 'cables.svg',
    Gaming: 'gaming.svg',
    'Laptop Accessories': 'laptop.svg',
    'Mice & Keyboards': 'mice-keyboard.svg',
    'Monitors & Displays': 'monitor.svg',
    Networking: 'networking.svg',
    'Smart Home': 'smart-home.svg',
    Storage: 'storage.svg',
    'Wearables & Mobile': 'wearable.svg',
  };
  categoryImage(category: string): string | null {
    const direct = this.store.mediaFor('category:' + category);
    if (direct) return direct;
    const original = this.categoryAssets[category];
    if (original) return '/editorial/categories/' + original;
    for (const p of this.products()) {
      if (p.category === category) {
        const photo = this.store.imageFor(p);
        if (photo) return photo;
      }
    }
    return null;
  }
  hideImage(event: Event) {
    (event.target as HTMLImageElement).hidden = true;
  }
}
