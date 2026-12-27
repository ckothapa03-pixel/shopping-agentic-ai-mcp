import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';import { CurrencyPipe } from '@angular/common';
import { Api,Product,errorMessage } from '../../core/api';import { Store } from '../../core/store';import { Photo } from '../../shared/photo';
@Component({imports:[RouterLink,CurrencyPipe,Photo],template:`
<div class="breadcrumb"><a routerLink="/">Home</a> / Compare</div><div class="section-head"><h1>Compare products</h1><a routerLink="/catalog">Add more products →</a></div>
@if(store.compare().length<2){<div class="empty"><h2>Select at least two products</h2><p>Use Compare on product cards to select up to four products.</p><a class="btn primary" routerLink="/catalog">Browse products</a></div>}
@else{<div class="head-actions"><button class="btn" (click)="load()" [disabled]="busy()">Refresh comparison</button></div>@if(error()){<p class="inline-error">{{error()}}</p>}@if(busy()){<p role="status">Loading comparison…</p>}
<div class="compare-grid" [style.--compare-count]="selected().length">@for(p of selected();track p.id){<article class="panel compare-column"><button class="link-button" (click)="remove(p)">Remove ×</button><div class="compare-photo"><sw-photo [product]="p"/></div><h3><a [routerLink]="['/product',p.id]">{{p.name}}</a></h3><div><small>Price</small><strong>{{p.price|currency:'INR':'symbol':'1.0-2'}}</strong></div><div><small>Rating</small><strong>★ {{p.rating_avg}} ({{p.rating_count}})</strong></div><div><small>Availability</small><strong>{{p.stock}} available</strong></div><div><small>Brand</small><strong>{{p.brand}}</strong></div><div><small>Category</small><strong>{{p.category}}</strong></div><div><small>About</small><p>{{p.description}}</p></div><button class="btn primary" (click)="store.add(p)" [disabled]="!p.stock||store.busy()">Add to cart</button></article>}</div>}
`})
export class ComparePage{
 store=inject(Store);api=inject(Api);fresh=signal<Product[]>([]);error=signal('');busy=signal(false);selected=()=>this.store.compare().map(p=>this.fresh().find(f=>f.id===p.id)??p);constructor(){void this.load()}
 async load(){if(this.store.compare().length<2)return;this.busy.set(true);this.error.set('');try{this.fresh.set(await this.api.request<Product[]>('POST','/catalog/compare',{product_ids:this.store.compare().map(p=>p.id)}))}catch(e){this.error.set(errorMessage(e))}finally{this.busy.set(false)}}
 remove(p:Product){this.store.toggleCompare(p);void this.load()}
}
