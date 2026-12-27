import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Api, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
@Component({
  imports: [RouterLink, FormsModule],
  templateUrl: './auth-page.html',
})
export class AuthPage {
  api = inject(Api);
  store = inject(Store);
  route = inject(ActivatedRoute);
  router = inject(Router);
  mode = this.route.snapshot.data['mode'] as
    | 'login'
    | 'register'
    | 'reset'
    | 'otp';
  next = this.route.snapshot.queryParamMap.get('next') ?? '/';
  email = '';
  password = '';
  name = '';
  otp = '';
  busy = signal(false);
  error = signal('');
  message = signal('');
  otpSent = signal(false);
  showPassword = signal(false);
  safeNext() {
    return /^\/(?!\/)[^\\]*$/.test(this.next) &&
      !/^\/(login|login-otp|register|reset-password)(\/|\?|$)/.test(this.next)
      ? this.next
      : '/';
  }
  async submit() {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      if (this.mode === 'register') {
        await this.api.request('POST', '/auth/register', {
          email: this.email.trim(),
          full_name: this.name.trim(),
          password: this.password,
        });
        this.store.toast('Account created. Sign in with your new credentials.');
        await this.router.navigate(['/login'], {
          queryParams: { next: this.safeNext() },
        });
      } else {
        await this.store.signIn(this.email.trim(), this.password);
        this.store.toast(
          'Welcome back, ' +
            this.store.account()!.full_name.split(' ')[0] +
            '.',
        );
        await this.router.navigateByUrl(this.safeNext());
      }
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
      this.password = '';
    }
  }
  async requestOtp() {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    this.message.set('');
    try {
      const r = await this.api.request<{
        message: string;
      }>(
        'POST',
        this.mode === 'otp'
          ? '/auth/otp/request'
          : '/auth/password/reset/request',
        { email: this.email.trim() },
      );
      this.message.set(r.message);
      this.otpSent.set(true);
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
    }
  }
  async resetPassword() {
    if (this.busy()) return;
    this.busy.set(true);
    this.error.set('');
    try {
      if (this.mode === 'otp') {
        await this.store.signInOtp(this.email.trim(), this.otp);
        this.store.toast('Signed in.');
        await this.router.navigateByUrl(this.safeNext());
        return;
      }
      await this.api.request('POST', '/auth/password/reset/confirm', {
        email: this.email.trim(),
        otp_code: this.otp,
        new_password: this.password,
      });
      this.store.expireSession();
      this.store.toast('Password updated. Sign in again.');
      await this.router.navigate(['/login']);
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.busy.set(false);
      this.password = '';
      this.otp = '';
    }
  }
}
