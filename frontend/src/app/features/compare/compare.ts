import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { CurrencyPipe } from '@angular/common';
import { Api, Product, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
import { Photo } from '../../shared/photo';
@Component({
  imports: [RouterLink, CurrencyPipe, Photo],
  templateUrl: './compare-page.html',
})
export class ComparePage {
  store = inject(Store);
  api = inject(Api);
  fresh = signal<Product[]>([]);
  error = signal('');
  busy = signal(false);
  selected = () =>
    this.store
      .compare()
      .map((p) => this.fresh().find((f) => f.id === p.id) ?? p);
  constructor() {
    void this.load();
  }
  async load() {
    if (this.store.compare().length < 2) return;
    this.busy.set(true);
    this.error.set('');
    try {
      this.fresh.set(
        await this.api.request<Product[]>('POST', '/catalog/compare', {
          product_ids: this.store.compare().map((p) => p.id),
        }),
      );
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
    }
  }
  remove(p: Product) {
    this.store.toggleCompare(p);
    void this.load();
  }
}
