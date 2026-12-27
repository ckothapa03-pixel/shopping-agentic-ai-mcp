import { Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Catalog, Product, errorMessage } from '../../core/api';
import { ProductCard } from '../../shared/product-card';
import { Store } from '../../core/store';

@Component({imports:[RouterLink,ProductCard],template:`
<section class="retail-hero">
  <div class="retail-hero-copy">
    <p class="hero-eyebrow">Electronics & accessories</p>
    <h1>Upgrade your<br class="wide-break"> everyday tech.</h1>
    <p>Find the right gear for work, play and everything in between. Shop by brand, budget or category.</p>
    <div class="hero-actions">
      <a class="btn primary" routerLink="/catalog">Shop electronics <span aria-hidden="true">→</span></a>
      <a class="btn hero-secondary" routerLink="/catalog" [queryParams]="{max_price:1000}">Shop under ₹1,000</a>
    </div>
  </div>
  <div class="retail-hero-image"><img src="/editorial/tech-workspace.webp" alt="A modern desk with a laptop, headphones, keyboard and mouse" fetchpriority="high" width="1536" height="1024"></div>
</section>

@if(store.facets().categories.length){
<section class="retail-categories" aria-labelledby="category-heading">
  <div class="retail-section-head"><h2 id="category-heading">Shop by category</h2><a routerLink="/catalog">View all <span aria-hidden="true">→</span></a></div>
  <div class="retail-category-rail">
  @for(category of store.facets().categories;track category){
    <a class="retail-category" routerLink="/catalog" [queryParams]="{category:category}">
      <span class="retail-category-visual">
        @if(categoryImage(category);as img){<img [src]="img" alt="" loading="lazy" (error)="hideImage($event)">}
        @else{<span class="category-initial" aria-hidden="true">{{category.slice(0,1)}}</span>}
      </span>
      <span>{{category}}</span>
    </a>
  }
  </div>
</section>
}

@if(error()){
<section class="empty error-state"><h2>Can't load the catalog right now</h2><p>{{error()}}</p><button class="btn primary" (click)="load()">Try again</button></section>
}@else if(loading()){
<section class="retail-section"><div class="retail-section-head"><h2>Featured products</h2></div><div class="product-grid retail-product-grid">@for(i of skeleton;track i){<div class="skeleton"></div>}</div></section>
}@else{
  @if(deals().length){
  <section class="retail-section retail-deals" aria-labelledby="deals-heading">
    <div class="retail-section-head"><div><h2 id="deals-heading">Great value picks</h2><p>Save against the listed MRP.</p></div><a routerLink="/catalog" [queryParams]="{in_stock:true}">View all products <span aria-hidden="true">→</span></a></div>
    <div class="product-grid retail-product-grid">@for(p of deals();track p.id){<sw-product [product]="p"/>}</div>
  </section>
  }
  <section class="retail-budget" aria-labelledby="budget-heading">
    <div><h2 id="budget-heading">Shop your budget</h2><p>Find products within your price range.</p></div>
    <div class="budget-options">
      @for(amount of budgets;track amount.value){<a routerLink="/catalog" [queryParams]="{max_price:amount.value,in_stock:true}"><span>Under</span><strong>{{amount.label}}</strong><span aria-hidden="true">→</span></a>}
    </div>
  </section>
  @if(popular().length){
  <section class="retail-section" aria-labelledby="popular-heading">
    <div class="retail-section-head"><div><h2 id="popular-heading">Top-rated electronics</h2><p>Explore products with high customer ratings.</p></div><a routerLink="/catalog" [queryParams]="{sort_by:'highest_rated',in_stock:true}">Explore more <span aria-hidden="true">→</span></a></div>
    <div class="product-grid retail-product-grid">@for(p of popular();track p.id){<sw-product [product]="p"/>}</div>
  </section>
  }@else if(!deals().length){<section class="empty"><h2>No products available</h2><a class="btn primary" routerLink="/catalog">Browse the catalog</a></section>}
}
`})
export class HomePage {
  api=inject(Api);store=inject(Store);
  loading=signal(true);error=signal('');products=signal<Product[]>([]);
  skeleton=Array.from({length:5},(_,i)=>i);budgets=[{value:500,label:'₹500'},{value:1000,label:'₹1,000'},{value:2500,label:'₹2,500'},{value:5000,label:'₹5,000'}];
  savings(p:Product){return p.mrp>0&&p.price<p.mrp?Math.floor(100*(p.mrp-p.price)/p.mrp):0}
  deals=computed(()=>this.products().filter(p=>this.savings(p)>0).sort((a,b)=>this.savings(b)-this.savings(a)).slice(0,5));
  popular=computed(()=>{const ids=new Set(this.deals().map(p=>p.id));return this.products().filter(p=>!ids.has(p.id)).slice(0,10)});
  constructor(){void this.load()}
  async load(){this.loading.set(true);this.error.set('');try{const r=await this.api.get<Catalog>('/catalog',{limit:40,in_stock:true,sort_by:'highest_rated'});this.products.set(r.items)}catch(e){this.error.set(errorMessage(e))}finally{this.loading.set(false)}}
  private categoryAssets:Record<string,string>={'Audio':'headphones.svg','Cables & Chargers':'cables.svg','Gaming':'gaming.svg','Laptop Accessories':'laptop.svg','Mice & Keyboards':'mice-keyboard.svg','Monitors & Displays':'monitor.svg','Networking':'networking.svg','Smart Home':'smart-home.svg','Storage':'storage.svg','Wearables & Mobile':'wearable.svg'};
  categoryImage(category:string):string|null{const direct=this.store.mediaFor('category:'+category);if(direct)return direct;const original=this.categoryAssets[category];if(original)return '/editorial/categories/'+original;for(const p of this.products()){if(p.category===category){const photo=this.store.imageFor(p);if(photo)return photo}}return null}
  hideImage(event:Event){(event.target as HTMLImageElement).hidden=true}
}
