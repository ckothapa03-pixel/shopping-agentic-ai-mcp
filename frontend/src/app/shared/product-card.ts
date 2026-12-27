import { Component, input, inject } from '@angular/core';
import { CurrencyPipe, DecimalPipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { Product } from '../core/api';import { Store } from '../core/store';import { Photo } from './photo';
@Component({selector:'sw-product',imports:[CurrencyPipe,DecimalPipe,RouterLink,Photo],template:`
<article class="product-card">
 <a class="product-picture" [routerLink]="['/product', product().id]" [attr.aria-label]="'View '+product().name"><sw-photo [product]="product()"></sw-photo></a>
 @if(discount()>0){<span class="discount-pill">{{discount()}}% off MRP</span>}
 <button class="icon wish" type="button" [class.active]="store.saved(product().id)" (click)="store.toggleWishlist(product())" [attr.aria-pressed]="store.saved(product().id)" [attr.aria-label]="store.saved(product().id)?'Remove from wishlist':'Save to wishlist'" [disabled]="store.busy()">{{store.saved(product().id)?'♥':'♡'}}</button>
 <div class="product-body">
 <small class="product-brand">{{product().brand}} · {{product().category}}</small>
 <a class="product-name" [routerLink]="['/product',product().id]">{{product().name}}</a>
 <div class="rating"><span>★</span> {{product().rating_avg | number:'1.1-1'}} <span class="muted">({{product().rating_count}})</span></div>
 <div class="price-row"><strong>{{product().price | currency:'INR':'symbol':'1.0-2'}}</strong>@if(product().mrp>product().price){<del>{{product().mrp | currency:'INR':'symbol':'1.0-2'}}</del>}</div>
 <small class="availability" [class.unavailable]="!product().stock">{{product().stock?'In stock':'Out of stock'}}</small>
 <div class="product-bottom">
 @if(quantity()>0){<div class="quantity"><button (click)="store.quantity(product().id,quantity()-1)" [disabled]="store.busy()" aria-label="Decrease quantity">−</button><span>{{quantity()}}</span><button (click)="store.quantity(product().id,quantity()+1)" [disabled]="store.busy()||quantity()>=product().stock" aria-label="Increase quantity">+</button></div>}
 @else{<button type="button" class="btn primary add" (click)="store.add(product())" [disabled]="!product().stock||store.busy()">{{product().stock?'Add to cart':'Out of stock'}}</button>}
 <button class="btn compare-icon" (click)="store.toggleCompare(product())" [attr.aria-pressed]="store.compared(product().id)" [class.selected]="store.compared(product().id)" [attr.aria-label]="store.compared(product().id)?'Remove from comparison':'Compare product'" title="Compare">⇄</button></div>
 </div>
</article>`})
export class ProductCard {product=input.required<Product>();store=inject(Store);discount=()=>{const p=this.product();return p.mrp>0&&p.price<p.mrp?Math.floor((p.mrp-p.price)*100/p.mrp):0};quantity=()=>this.store.cart().find(l=>l.product_id===this.product().id)?.quantity??0}
