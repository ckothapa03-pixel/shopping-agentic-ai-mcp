import { Component, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Api, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
interface Review {
  id: number;
  rating: number;
  title: string | null;
  body: string | null;
  created_at: string | null;
}
interface ReviewEligibility { eligible: boolean; review: Review | null; }
interface ReviewSubmission { review: Review; rating_avg: number; rating_count: number; }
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
  readonly updated = output<{ rating_avg: number; rating_count: number }>();
  readonly store = inject(Store);
  readonly eligibility = signal<ReviewEligibility | null>(null);
  readonly reviewError = signal("");
  readonly saving = signal(false);
  readonly saved = signal(false);
  reviewRating = 5;
  reviewTitle = "";
  reviewBody = "";
  private ownerGeneration = 0;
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
    effect(() => {
      const id = this.productId();
      const account = this.store.account();
      const g = ++this.ownerGeneration;
      this.eligibility.set(null);
      this.reviewError.set("");
      this.saved.set(false);
      this.saving.set(false);
      this.reviewRating = 5; this.reviewTitle = ""; this.reviewBody = "";
      if (account) void this.loadEligibility(id, g);
    });
  }
  private async loadEligibility(id: number, g: number) {
    try {
      const result = await this.api.get<ReviewEligibility>(`/catalog/${id}/my-review`);
      if (g !== this.ownerGeneration) return;
      this.eligibility.set(result);
      if (result.review) {
        this.reviewRating = result.review.rating;
        this.reviewTitle = result.review.title ?? "";
        this.reviewBody = result.review.body ?? "";
      }
    } catch (e) {
      if (g === this.ownerGeneration) this.reviewError.set(errorMessage(e));
    }
  }
  async submit() {
    if (!this.eligibility()?.eligible || this.saving() || !this.reviewTitle.trim() || !this.reviewBody.trim()) return;
    const g = this.ownerGeneration;
    const id = this.productId();
    this.saving.set(true);
    this.saved.set(false);
    this.reviewError.set("");
    try {
      const result = await this.api.request<ReviewSubmission>("PUT", `/catalog/${id}/my-review`,
        { rating: Number(this.reviewRating), title: this.reviewTitle.trim(), body: this.reviewBody.trim() });
      if (g !== this.ownerGeneration) return;
      this.eligibility.set({ eligible: true, review: result.review });
      this.saved.set(true);
      this.updated.emit({rating_avg: result.rating_avg, rating_count: result.rating_count});
      this.rating = ""; this.sort = "newest"; this.refresh();
    } catch (e) {
      if (g === this.ownerGeneration) this.reviewError.set(errorMessage(e));
    } finally {
      if (g === this.ownerGeneration) this.saving.set(false);
    }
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
