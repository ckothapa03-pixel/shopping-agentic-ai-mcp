import { Component, input, inject, signal, effect } from '@angular/core';
import { Product } from '../core/api';
import { Store } from '../core/store';
@Component({
  selector: 'sw-photo',
  templateUrl: './photo.html',
  styles: [
    `
      :host {
        position: relative;
        display: grid;
        place-items: center;
        width: 100%;
        height: 100%;
        min-height: 100px;
        overflow: hidden;
      }
      img {
        width: 100%;
        height: 100%;
        object-fit: contain;
        mix-blend-mode: multiply;
      }
      .photo-empty {
        display: grid;
        gap: 5px;
        place-items: center;
        text-align: center;
        color: #627477;
        padding: 18px;
        font-size: 1.2rem;
        font-weight: 700;
      }
      .photo-empty small {
        font-size: 0.72rem;
        font-weight: 400;
        color: #74868a;
      }
    `,
  ],
})
export class Photo {
  product = input.required<Product>();
  store = inject(Store);
  broken = signal(false);
  photo = () => this.store.imageFor(this.product());
  illustration = () => this.store.illustrationFor(this.product());
  src = () => this.photo() || this.illustration();
  constructor() {
    effect(() => {
      this.src();
      this.broken.set(false);
    });
  }
}
