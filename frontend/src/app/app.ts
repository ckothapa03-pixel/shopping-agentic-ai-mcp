import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink, RouterLinkActive, RouterOutlet, NavigationEnd } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Store } from './core/store';
import { Chat } from './features/chat/chat';
@Component({selector:'app-root',imports:[RouterOutlet,RouterLink,RouterLinkActive,FormsModule,Chat],template:`
<a class="skip" href="#main">Skip to content</a>
<header class="site-header"><div class="wrap header-inner">
 <a class="logo" routerLink="/" aria-label="Shopwise home"><span class="logo-mark">S</span><span>shopwise<span class="logo-dot">.</span></span></a>
 <form class="header-search" (ngSubmit)="search()"><label class="sr-only" for="siteSearch">Search products</label><span aria-hidden="true" class="search-icon">⌕</span><input id="siteSearch" name="search" [(ngModel)]="query" maxlength="200" placeholder="Search for products, brands and more"><button type="submit">Search</button></form>
 <nav class="header-actions" aria-label="Account and cart">
  <a routerLink="/wishlist" routerLinkActive="active" aria-label="Wishlist"><span class="header-symbol" aria-hidden="true">♡</span><span class="action-label">Wishlist</span>@if(store.wishlist().length){<span class="badge-count">{{store.wishlist().length}}</span>}</a>
  <a routerLink="/cart" routerLinkActive="active" aria-label="Cart"><span class="retail-cart-icon" aria-hidden="true"></span><span class="action-label">Cart</span>@if(store.cartCount()){<span class="badge-count">{{store.cartCount()}}</span>}</a>
  @if(store.account();as account){<a routerLink="/account" routerLinkActive="active" class="account-link" aria-label="Account"><span class="avatar">{{account.full_name.slice(0,1).toUpperCase()}}</span><span class="action-label">Account</span></a>}
  @else{<a routerLink="/login" class="sign-in">Sign in</a>}
 </nav>
</div><nav class="category-nav" aria-label="Store navigation"><div class="wrap category-inner"><a class="all-products-nav" routerLink="/catalog" [queryParams]="{}"><span aria-hidden="true">☰</span> All products</a>@for(c of store.facets().categories;track c){<a routerLink="/catalog" [queryParams]="{category:c}">{{c}}</a>}<a routerLink="/orders" class="orders-link">My orders</a></div></nav></header>
<main id="main" class="wrap page-content"><router-outlet/></main>
@if(store.compare().length>0){<div class="compare-tray"><span><strong>{{store.compare().length}}</strong> selected for comparison</span><div><button class="btn subtle" (click)="store.compare.set([])">Clear</button>@if(store.compare().length>=2){<a class="btn primary" routerLink="/compare">Compare</a>}@else{<button class="btn primary" disabled>Compare</button>}</div></div>}
@if(store.notice();as n){<div class="toast" [class.error]="n.error" role="status"><span>{{n.text}}</span><button (click)="store.notice.set(null)" aria-label="Dismiss notification">×</button></div>}
<sw-chat/>
<footer class="site-footer"><div class="wrap footer-inner"><div class="footer-brand"><a class="logo" routerLink="/" aria-label="Shopwise home"><span class="logo-mark">S</span><span>shopwise<span class="logo-dot">.</span></span></a><p>Electronics and accessories, all in one place.</p></div><nav aria-label="Shop"><strong>Shop</strong><a routerLink="/catalog">All products</a><a routerLink="/catalog" [queryParams]="{sort_by:'highest_rated'}">Top-rated products</a><a routerLink="/catalog" [queryParams]="{max_price:1000}">Under ₹1,000</a></nav><nav aria-label="Account"><strong>My account</strong><a routerLink="/account">Profile</a><a routerLink="/orders">My orders</a><a routerLink="/wishlist">Wishlist</a><a routerLink="/cart">Cart</a></nav></div><div class="wrap footer-bottom"><small>© 2026 Chaithanya Kothapalli · AI Engineer</small><small>Payment option: Cash on delivery</small></div></footer>
`})
export class App{
  store=inject(Store);router=inject(Router);query='';
  constructor(){this.router.events.subscribe(e=>{if(e instanceof NavigationEnd){this.query=this.router.parseUrl(e.urlAfterRedirects).queryParams['q']??'';}})}
  search(){void this.router.navigate(['/catalog'],{queryParams:{q:this.query.trim()||null}})}
}
