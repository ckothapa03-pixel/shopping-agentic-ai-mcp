import { Component, inject, signal } from '@angular/core';import { FormsModule } from '@angular/forms';
import { ActivatedRoute,Router,RouterLink } from '@angular/router';import { Api,errorMessage } from '../../core/api';import { Store } from '../../core/store';
@Component({imports:[RouterLink,FormsModule],template:`
<section class="auth-shell"><div class="auth-aside"><span class="logo-mark">S</span><h1>Your next upgrade starts here.</h1><p>Keep your cart, saved products and orders together in your Shopwise account.</p><a routerLink="/catalog">Browse products without signing in →</a></div><div class="auth-panel panel">
 <h1>{{mode==='register'?'Create an account':mode==='reset'?'Reset password':mode==='otp'?'Sign in with email code':'Sign in'}}</h1>
 @if(mode==='login'){<p class="muted">Enter your email and password.</p>}
 @if(error()){<p role="alert" class="inline-error">{{error()}}</p>}
 @if(message()){<p role="status" class="inline-success">{{message()}}</p>}
 @if(mode==='reset'||mode==='otp'){
  @if(!otpSent()){<form (ngSubmit)="requestOtp()"><label>Email address<input type="email" name="email" autocomplete="email" required maxlength="254" [(ngModel)]="email"></label><button type="submit" class="btn primary full" [disabled]="busy()||!email">{{busy()?'Sending…':mode==='otp'?'Send sign-in code':'Send reset code'}}</button></form>}
  @else {<form (ngSubmit)="resetPassword()"><label>Email address<input name="email" type="email" readonly [(ngModel)]="email"></label><label>Six-digit email code<input name="otp" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="one-time-code" required [(ngModel)]="otp"></label>@if(mode==='reset'){<label>New password<input type="password" name="new_password" autocomplete="new-password" required [(ngModel)]="password"></label>}<button class="btn primary full" type="submit" [disabled]="busy()||otp.length!==6||(mode==='reset'&&!password)">{{mode==='otp'?'Sign in':'Reset password'}}</button><button type="button" class="link-button" (click)="requestOtp()" [disabled]="busy()">Send another code</button><button type="button" class="link-button" (click)="otpSent.set(false)">Change email</button></form>}
  @if(mode==='otp'){<p class="muted">Email code sign-in is available once your account email is verified. Sign in with your password to verify it from My account.</p>}<p><a routerLink="/login" [queryParams]="{next:next}">Back to sign in</a></p>
 }@else{
 <form (ngSubmit)="submit()">
 @if(mode==='register'){<label>Full name<input name="full_name" autocomplete="name" maxlength="120" required [(ngModel)]="name"></label>}
 <label>Email address<input name="email" type="email" autocomplete="email" maxlength="254" required [(ngModel)]="email" placeholder="you@example.com"></label>
 <label>Password<input [type]="showPassword()?'text':'password'" name="password" [autocomplete]="mode==='register'?'new-password':'current-password'" required maxlength="1024" [(ngModel)]="password"></label>
 <div class="auth-options"><label class="check"><input type="checkbox" name="show" [ngModel]="showPassword()" (ngModelChange)="showPassword.set($event)"> Show password</label>@if(mode==='login'){<a routerLink="/reset-password">Forgot password?</a>}</div>
 <button type="submit" class="btn primary full" [disabled]="busy()||!email||!password||(mode==='register'&&!name)">{{busy()?'Please wait…':mode==='register'?'Create account':'Sign in'}}</button>
 </form>
 @if(mode==='login'){<div class="auth-divider"><span>or</span></div><a class="btn full" routerLink="/login-otp" [queryParams]="{next:next}">Sign in with email code</a>}
 <p class="auth-switch">@if(mode==='register'){Already registered? <a routerLink="/login" [queryParams]="{next:next}">Sign in</a>}@else{New to Shopwise? <a routerLink="/register" [queryParams]="{next:next}">Create an account</a>}</p>
 }
</div></section>`})
export class AuthPage{
 api=inject(Api);store=inject(Store);route=inject(ActivatedRoute);router=inject(Router);
 mode=this.route.snapshot.data['mode'] as 'login'|'register'|'reset'|'otp';next=this.route.snapshot.queryParamMap.get('next')??'/';
 email='';password='';name='';otp='';busy=signal(false);error=signal('');message=signal('');otpSent=signal(false);showPassword=signal(false);
 safeNext(){return /^\/(?!\/)[^\\]*$/.test(this.next)&&!/^\/(login|login-otp|register|reset-password)(\/|\?|$)/.test(this.next)?this.next:'/'}
 async submit(){if(this.busy())return;this.busy.set(true);this.error.set('');try{if(this.mode==='register'){await this.api.request('POST','/auth/register',{email:this.email.trim(),full_name:this.name.trim(),password:this.password});this.store.toast('Account created. Sign in with your new credentials.');await this.router.navigate(['/login'],{queryParams:{next:this.safeNext()}})}else{await this.store.signIn(this.email.trim(),this.password);this.store.toast('Welcome back, '+this.store.account()!.full_name.split(' ')[0]+'.');await this.router.navigateByUrl(this.safeNext())}}catch(e){this.error.set(errorMessage(e))}finally{this.busy.set(false);this.password=''}}
 async requestOtp(){if(this.busy())return;this.busy.set(true);this.error.set('');this.message.set('');try{const r=await this.api.request<{message:string}>('POST',this.mode==='otp'?'/auth/otp/request':'/auth/password/reset/request',{email:this.email.trim()});this.message.set(r.message);this.otpSent.set(true)}catch(e){this.error.set(errorMessage(e))}finally{this.busy.set(false)}}
 async resetPassword(){if(this.busy())return;this.busy.set(true);this.error.set('');try{if(this.mode==='otp'){await this.store.signInOtp(this.email.trim(),this.otp);this.store.toast('Signed in.');await this.router.navigateByUrl(this.safeNext());return}await this.api.request('POST','/auth/password/reset/confirm',{email:this.email.trim(),otp_code:this.otp,new_password:this.password});this.store.expireSession();this.store.toast('Password updated. Sign in again.');await this.router.navigate(['/login'])}catch(e){this.error.set(errorMessage(e))}finally{this.busy.set(false);this.password='';this.otp=''}}
}
