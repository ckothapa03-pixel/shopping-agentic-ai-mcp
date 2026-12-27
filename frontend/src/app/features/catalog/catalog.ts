import { Component, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Api, Catalog, errorMessage } from '../../core/api';
import { ProductCard } from '../../shared/product-card';
import { Store } from '../../core/store';
@Component({imports:[RouterLink,FormsModule,ProductCard],template:`
<section>
 <div class="breadcrumb"><a routerLink="/">Home</a> / Catalog</div>
 <div class="section-head catalog-head"><div><h1>{{category|| (q?'Search results':'All products')}}</h1><p class="muted">{{result()?.total??0}} products@if(q){ · “{{q}}”}</p></div><div class="head-actions"><label for="sort">Sort by</label><select id="sort" name="sort" [(ngModel)]="sort" (ngModelChange)="apply()"><option value="relevance">Recommended</option><option value="highest_rated">Highest rated</option><option value="price_low_to_high">Price: low to high</option><option value="price_high_to_low">Price: high to low</option><option value="name_ascending">Name: A–Z</option></select></div></div>
 <div class="catalog-layout">
 <aside class="filter-panel panel"><div class="section-head"><h2>Filters</h2><button class="link-button" (click)="reset()">Reset</button></div>
 <form (ngSubmit)="apply()"><label>Category<select name="category" [(ngModel)]="category"><option value="">All categories</option>@for(c of facets().categories;track c){<option [value]="c">{{c}}</option>}</select></label>
 <label>Brand<select name="brand" [(ngModel)]="brand"><option value="">All brands</option>@for(b of facets().brands;track b){<option [value]="b">{{b}}</option>}</select></label>
 <label>Price range (₹)</label><div class="filter-price"><input type="number" name="min" min="0" placeholder="Min" [(ngModel)]="minPrice" aria-label="Minimum price"><input type="number" name="max" min="0" placeholder="Max" [(ngModel)]="maxPrice" aria-label="Maximum price"></div>
 <label>Minimum rating<select name="rating" [(ngModel)]="rating"><option [ngValue]="null">Any rating</option><option [ngValue]="4">4 stars and up</option><option [ngValue]="3">3 stars and up</option></select></label>
 <label class="check"><input type="checkbox" name="stock" [(ngModel)]="stock"> In stock only</label><button class="btn primary full" type="submit">Apply filters</button></form></aside>
 <div class="catalog-results">
 @if(error()){<div class="empty error-state"><h2>Could not load products</h2><p>{{error()}}</p><button class="btn primary" (click)="load()">Try again</button></div>}
 @else if(loading()){<div class="product-grid">@for(i of skeleton;track i){<div class="skeleton"></div>}</div>}
 @else if(result()?.items?.length){<div class="product-grid">@for(p of result()!.items;track p.id){<sw-product [product]="p"/>}</div>}
 @else{<div class="empty"><h2>No matching products</h2><p>Try another search or adjust your filters.</p><button class="btn primary" (click)="reset()">Clear filters</button></div>}
 @if(!loading()&&!error()&&result()&&result()!.total>pageSize){<nav class="pagination" aria-label="Catalog pages"><button class="btn" (click)="pageBy(-1)" [disabled]="offset===0">← Previous</button><span>Page {{offset/pageSize+1}} of {{pages()}}</span><button class="btn" (click)="pageBy(1)" [disabled]="offset+pageSize>=result()!.total">Next →</button></nav>}
 </div></div>
</section>`})
export class CatalogPage {
  api=inject(Api);route=inject(ActivatedRoute);router=inject(Router);store=inject(Store);
  loading=signal(true);error=signal('');result=signal<Catalog|null>(null);
  facets=this.store.facets;
  skeleton=Array.from({length:8},(_,i)=>i);pageSize=16;offset=0;q='';category='';brand='';minPrice:number|null=null;maxPrice:number|null=null;rating:number|null=null;stock=false;sort='relevance';private requestId=0;
  constructor(){this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe(p=>{
    this.q=p.get('q')??'';this.category=p.get('category')??'';this.brand=p.get('brand')??'';this.minPrice=this.num(p.get('min_price'));this.maxPrice=this.num(p.get('max_price'));this.rating=this.num(p.get('min_rating'));this.stock=p.get('in_stock')==='true';this.sort=p.get('sort_by')??'relevance';this.offset=Math.max(0,Math.floor((this.num(p.get('offset'))??0)/this.pageSize)*this.pageSize);void this.load();
  })}
  num(v:string|null){if(v===null||v==='')return null;const n=Number(v);return Number.isFinite(n)&&n>=0?n:null}
  params(){return {q:this.q.trim()||null,category:this.category||null,brand:this.brand||null,min_price:this.minPrice,max_price:this.maxPrice,min_rating:this.rating,in_stock:this.stock||null,sort_by:this.sort==='relevance'?null:this.sort,offset:this.offset||null}}
  async load(){const id=++this.requestId;this.loading.set(true);this.error.set('');try{const r=await this.api.get<Catalog>('/catalog',{...this.params(),limit:this.pageSize});if(id===this.requestId)this.result.set(r)}catch(e){if(id===this.requestId)this.error.set(errorMessage(e))}finally{if(id===this.requestId)this.loading.set(false)}}
  apply(){if(this.minPrice!==null&&this.maxPrice!==null&&this.minPrice>this.maxPrice){this.error.set('Minimum price must be lower than maximum price.');return}this.offset=0;void this.router.navigate(['/catalog'],{queryParams:this.params()})}
  reset(){void this.router.navigate(['/catalog'])}
  pageBy(delta:number){this.offset=Math.max(0,this.offset+delta*this.pageSize);void this.router.navigate(['/catalog'],{queryParams:this.params()})}
  pages(){return Math.ceil((this.result()?.total??0)/this.pageSize)}
}
