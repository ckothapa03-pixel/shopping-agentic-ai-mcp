import { Component, effect, inject, signal, untracked } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Api, Product, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
import { Photo } from '../../shared/photo';
interface Recommendation extends Product {reason:string}
interface Message {role:'user'|'assistant';text:string;products:Recommendation[]}
interface ChatResponse {messages:Message[]}
@Component({selector:'sw-chat',imports:[FormsModule,RouterLink,CurrencyPipe,Photo],template:`
<button class="assistant-launch" aria-label="Shopping assistant" [attr.aria-expanded]="open()" (click)="toggle()"><span class="assistant-spark" aria-hidden="true">✦</span><span>Shopping assistant</span></button>
@if(open()){
<section class="assistant-panel" aria-label="Shopping assistant">
 <header class="assistant-header"><div class="assistant-icon" aria-hidden="true">✦</div><div><strong>Shopwise AI</strong><small>Product &amp; policy assistant</small></div><button type="button" class="assistant-close" aria-label="Close assistant" (click)="toggle()">×</button></header>
 <div class="assistant-tools"><span><span class="assistant-dot" [class.online]="available()"></span>{{available()?'AI configured':loading()?'Connecting…':'AI unavailable'}}</span><button type="button" class="link-button" (click)="clear()" [disabled]="loading()||sending()||!messages().length">Clear chat</button></div>
 <div class="assistant-conversation" aria-live="polite">
 @if(loading()){<p class="muted">Loading conversation…</p>}
 @else{
 @if(!messages().length){<div class="assistant-welcome"><h3>What are you shopping for?</h3><p>Ask me to find products, compare options or explain store policies.</p></div>
 <div class="assistant-suggestions">@for(prompt of suggestions;track prompt){<button type="button" (click)="send(prompt)" [disabled]="!available()||sending()">{{prompt}}</button>}</div>}
 @for(m of messages();track $index){
 <div class="assistant-message" [attr.data-turn]="$index" [class.my-message]="m.role==='user'"><small>{{m.role==='user'?'You':'Shopwise AI'}}</small><div class="assistant-text">{{m.text}}</div></div>
 @for(p of m.products;track p.id){
 <article class="assistant-recommendation">
   <div class="assistant-product">
     <a [routerLink]="['/product',p.id]" (click)="toggle()" class="assistant-photo"><sw-photo [product]="p"/></a>
     <div><a [routerLink]="['/product',p.id]" (click)="toggle()" class="assistant-product-name">{{p.name}}</a>
       <strong>{{p.price|currency:'INR':'symbol':'1.0-2'}}</strong>
       <small class="assistant-product-meta">★ {{p.rating_avg}} / 5 · {{p.stock?'In stock':'Out of stock'}}</small>
       <div class="assistant-card-actions">
         <button class="btn primary" type="button" [disabled]="!p.stock||store.busy()" (click)="store.add(p)">{{p.stock?'Add to cart':'Out of stock'}}</button>
         <button class="btn" type="button" [attr.aria-label]="store.saved(p.id)?'Remove from wishlist':'Save to wishlist'" [attr.aria-pressed]="store.saved(p.id)" (click)="store.toggleWishlist(p)">{{store.saved(p.id)?'♥':'♡'}}</button>
         <button class="btn" type="button" [attr.aria-pressed]="store.compared(p.id)" (click)="store.toggleCompare(p)">{{store.compared(p.id)?'Compared':'Compare'}}</button>
       </div>
     </div>
   </div>
   <div class="assistant-reason"><strong>Why this product?</strong><p>{{p.reason}}</p></div>
 </article>}

 }
 @if(sending()){<p class="assistant-thinking" role="status">Checking the catalog…</p>}
 }
 @if(error()){<p class="inline-error" role="alert">{{error()}} <button class="link-button" (click)="reload()" [disabled]="sending()">Reconnect</button></p>}
 </div>
 <div class="assistant-bottom"><form (ngSubmit)="send(draft)"><label class="sr-only" for="assistant-message">Your message</label><input id="assistant-message" name="message" [(ngModel)]="draft" placeholder="Ask about products…" maxlength="2000" [disabled]="!available()||sending()||loading()"><button class="btn primary" type="submit" [disabled]="!draft.trim()||!available()||sending()||loading()">Send</button></form>
 <small>Messages go to the configured Gemini service. Never share passwords, OTPs or payment details. Confirm purchases yourself.</small></div>
</section>}
`})
export class Chat{
  api=inject(Api);store=inject(Store);open=signal(false);available=signal(false);loading=signal(false);sending=signal(false);error=signal('');messages=signal<Message[]>([]);draft='';
  suggestions=['Best headphones under ₹2,000','Compare gaming mice','What is the return policy?'];private generation=0;
  constructor(){effect(()=>{const opened=this.open();const ready=this.store.authReady();this.store.account()?.user_id;untracked(()=>{++this.generation;this.messages.set([]);this.available.set(false);this.sending.set(false);this.draft='';if(opened&&ready)void this.reload()})})}
  toggle(){this.open.update(x=>!x)}
  async reload(){
    const g=++this.generation;this.loading.set(true);this.error.set('');
    try{const s=await this.api.get<{available:boolean;message:string}>('/chat/status');const h=await this.api.get<ChatResponse>('/chat');if(g!==this.generation)return;this.available.set(s.available);this.messages.set(h.messages);if(!s.available)this.error.set(s.message);this.scroll()}
    catch(e){if(g===this.generation){this.available.set(false);this.error.set(errorMessage(e))}}
    finally{if(g===this.generation)this.loading.set(false)}
  }
  async send(raw:string){
    const message=raw.trim();if(!message||!this.available()||this.loading()||this.sending())return;
    const g=this.generation;this.sending.set(true);this.error.set('');
    try{const h=await this.api.request<ChatResponse>('POST','/chat/message',{message});if(g===this.generation){this.messages.set(h.messages);this.draft='';this.scroll()}}
    catch(e){if(g===this.generation)this.error.set(errorMessage(e))}
    finally{if(g===this.generation)this.sending.set(false)}
  }
  async clear(){if(this.sending()||this.loading()||!window.confirm('Clear this conversation?'))return;const g=this.generation;this.loading.set(true);try{await this.api.request('DELETE','/chat');if(g===this.generation){this.messages.set([]);this.error.set('')}}catch(e){if(g===this.generation)this.error.set(errorMessage(e))}finally{if(g===this.generation)this.loading.set(false)}}
  private scroll(){requestAnimationFrame(()=>{const c=document.querySelector('.assistant-conversation');if(c){const turns=c.querySelectorAll('.assistant-message');const last=turns.item(turns.length-1) as HTMLElement|null;if(last)last.scrollIntoView({block:'start',behavior:'instant'});else c.scrollTop=0}})}
}
