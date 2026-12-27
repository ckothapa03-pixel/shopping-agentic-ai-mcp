import { Component, effect, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorMessage } from '../../core/api';
interface Review {
  id: number;
  rating: number;
  title: string | null;
  body: string | null;
  created_at: string | null;
}
interface ReviewPage {
  items: Review[];
  total: number;
  limit: number;
  offset: number;
}
@Component({
  selector: 'sw-product-reviews',
  imports: [FormsModule],
  templateUrl: './product-reviews.html',
})
export class ProductReviews {
  readonly productId = input.required<number>();
  private readonly api = inject(Api);
  readonly items = signal<Review[]>([]);
  readonly total = signal(0);
  readonly loading = signal(false);
  readonly error = signal('');
  readonly offset = signal(0);
  readonly limit = 10;
  rating = '';
  sort = 'newest';
  private generation = 0;
  constructor() {
    effect(() => {
      const id = this.productId();
      void this.load(id, 0);
    });
  }
  refresh() {
    void this.load(this.productId(), 0);
  }
  page(delta: number) {
    void this.load(
      this.productId(),
      Math.max(0, this.offset() + delta * this.limit),
    );
  }
  private async load(id: number, offset: number) {
    const generation = ++this.generation;
    this.loading.set(true);
    this.error.set('');
    try {
      const result = await this.api.get<ReviewPage>(
        '/catalog/' + id + '/reviews',
        { rating: this.rating, sort: this.sort, limit: this.limit, offset },
      );
      if (generation !== this.generation) return;
      this.items.set(result.items);
      this.total.set(result.total);
      this.offset.set(result.offset);
    } catch (error) {
      if (generation === this.generation) this.error.set(errorMessage(error));
    } finally {
      if (generation === this.generation) this.loading.set(false);
    }
  }
}
