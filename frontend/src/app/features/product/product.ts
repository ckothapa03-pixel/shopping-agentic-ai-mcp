import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { CurrencyPipe, DecimalPipe } from '@angular/common';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api, Product, errorMessage } from '../../core/api';import { Store } from '../../core/store';
import { Photo } from '../../shared/photo';import { ProductCard } from '../../shared/product-card';
@Component({imports:[RouterLink,CurrencyPipe,DecimalPipe,Photo,ProductCard],template:`
<div class="breadcrumb"><a routerLink="/">Home</a> / <a routerLink="/catalog">Catalog</a> / Product</div>
@if(loading()){<div class="empty">Loading product…</div>}
@else if(error()){<div class="empty error-state"><h1>Product unavailable</h1><p>{{error()}}</p><a class="btn primary" routerLink="/catalog">Back to catalog</a></div>}
@else if(product();as p){
<section class="product-detail panel"><div class="detail-media"><sw-photo [product]="p"/></div><div class="detail-copy">
 <p class="eyebrow">{{p.brand}} · {{p.category}}</p><h1>{{p.name}}</h1><p class="rating"><span>★</span> {{p.rating_avg | number:'1.1-1'}} · {{p.rating_count}} ratings</p><div class="detail-price"><strong>{{p.price|currency:'INR':'symbol':'1.0-2'}}</strong>@if(p.mrp>p.price){<del>{{p.mrp|currency:'INR':'symbol':'1.0-2'}}</del>}</div>
 <p class="stock" [class.out]="!p.stock">{{p.stock?'In stock · '+p.stock+' available':'Out of stock'}}</p><p>{{p.description||'No description available.'}}</p>
 <div class="detail-actions">@if(quantity(p.id)>0){<div class="quantity"><button (click)="store.quantity(p.id,quantity(p.id)-1)" [disabled]="store.busy()" aria-label="Decrease quantity">−</button><span>{{quantity(p.id)}}</span><button (click)="store.quantity(p.id,quantity(p.id)+1)" [disabled]="store.busy()||quantity(p.id)>=p.stock" aria-label="Increase quantity">+</button></div><a class="btn primary" routerLink="/cart">Go to cart</a>}@else{<button class="btn primary" (click)="store.add(p)" [disabled]="!p.stock||store.busy()">Add to cart</button>}<button class="btn" (click)="store.toggleWishlist(p)" [disabled]="store.busy()">{{store.saved(p.id)?'♥ Saved':'♡ Save'}}</button><button class="btn" (click)="store.toggleCompare(p)">{{store.compared(p.id)?'Remove comparison':'Compare'}}</button></div>
 <dl class="specs"><div><dt>SKU</dt><dd>{{p.sku}}</dd></div><div><dt>Brand</dt><dd>{{p.brand}}</dd></div><div><dt>Category</dt><dd>{{p.category}}</dd></div></dl>
</div></section>
@if(similar().length){<section class="section-block"><div class="section-head"><h2>Similar products</h2><a routerLink="/catalog" [queryParams]="{category:p.category}">Browse category →</a></div><div class="product-grid">@for(item of similar();track item.id){<sw-product [product]="item"/>}</div></section>}
}`})
export class ProductPage{
 api=inject(Api);route=inject(ActivatedRoute);store=inject(Store);product=signal<Product|null>(null);similar=signal<Product[]>([]);error=signal('');loading=signal(true);private generation=0;
 constructor(){this.route.paramMap.pipe(takeUntilDestroyed()).subscribe(p=>void this.load(Number(p.get('id'))))}
 quantity(id:number){return this.store.cart().find(x=>x.product_id===id)?.quantity??0}
 async load(id:number){const g=++this.generation;this.loading.set(true);this.error.set('');this.similar.set([]);try{const product=await this.api.get<Product>('/catalog/'+id);if(g!==this.generation)return;this.product.set(product);this.api.get<Product[]>('/catalog/'+id+'/similar').then(v=>{if(g===this.generation)this.similar.set(v)}).catch(()=>{})}catch(e){if(g===this.generation)this.error.set(errorMessage(e))}finally{if(g===this.generation)this.loading.set(false)}}
}
