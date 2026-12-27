import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import {
  Api,
  Account,
  Address,
  AddressInput,
  errorMessage,
} from '../../core/api';
import { Store } from '../../core/store';
const emptyAddress = (): AddressInput => ({
  label: 'Home',
  line1: '',
  city: '',
  state: '',
  pincode: '',
  is_default: false,
});
@Component({
  imports: [RouterLink, FormsModule],
  templateUrl: './account-page.html',
})
export class AccountPage {
  store = inject(Store);
  api = inject(Api);
  router = inject(Router);
  name = this.store.account()?.full_name ?? '';
  current = '';
  next = '';
  busy = signal(false);
  verified = signal<boolean | null>(null);
  verifyBusy = signal(false);
  codeSent = signal(false);
  verifyError = signal('');
  verifyMessage = signal('');
  code = '';
  constructor() {
    void this.loadVerification();
  }
  async loadVerification() {
    this.verifyError.set('');
    try {
      this.verified.set(
        (
          await this.api.get<{
            verified: boolean;
          }>('/account/email/status')
        ).verified,
      );
    } catch (e) {
      this.verifyError.set(errorMessage(e));
    }
  }
  async requestEmail() {
    if (this.verifyBusy()) return;
    this.verifyBusy.set(true);
    this.verifyError.set('');
    try {
      const r = await this.api.request<{
        message: string;
      }>('POST', '/account/email/verification/request');
      this.verifyMessage.set(r.message);
      await this.loadVerification();
      this.codeSent.set(!this.verified());
    } catch (e) {
      this.verifyError.set(errorMessage(e));
    } finally {
      this.verifyBusy.set(false);
    }
  }
  async confirmEmail() {
    if (this.verifyBusy()) return;
    this.verifyBusy.set(true);
    this.verifyError.set('');
    try {
      await this.api.request('POST', '/account/email/verification/confirm', {
        otp_code: this.code,
      });
      this.verified.set(true);
      this.codeSent.set(false);
      this.verifyMessage.set('Email verified.');
    } catch (e) {
      this.verifyError.set(errorMessage(e));
    } finally {
      this.verifyBusy.set(false);
      this.code = '';
    }
  }
  async save() {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      const a = await this.api.request<Account>('PATCH', '/account', {
        full_name: this.name.trim(),
      });
      this.store.account.set(a);
      this.store.toast('Profile updated.');
    } catch (e) {
      this.store.handle(e);
    } finally {
      this.busy.set(false);
    }
  }
  async changePassword() {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      await this.api.request('POST', '/account/password', {
        current_password: this.current,
        new_password: this.next,
      });
      this.store.expireSession();
      this.store.toast('Password updated. Sign in again.');
      await this.router.navigate(['/login']);
    } catch (e) {
      this.store.handle(e);
    } finally {
      this.busy.set(false);
      this.current = '';
      this.next = '';
    }
  }
}
@Component({
  imports: [RouterLink, FormsModule],
  templateUrl: './addresses-page.html',
})
export class AddressesPage {
  api = inject(Api);
  store = inject(Store);
  items = signal<Address[]>([]);
  loading = signal(true);
  error = signal('');
  busy = signal(false);
  editing = signal(false);
  editingId = signal<number | null>(null);
  draft = emptyAddress();
  constructor() {
    void this.load();
  }
  async load() {
    this.loading.set(true);
    this.error.set('');
    try {
      this.items.set(await this.api.get<Address[]>('/addresses'));
    } catch (e) {
      this.error.set(errorMessage(e));
    } finally {
      this.loading.set(false);
    }
  }
  newAddress() {
    this.editingId.set(null);
    this.draft = emptyAddress();
    this.editing.set(true);
  }
  edit(a: Address) {
    this.editingId.set(a.id);
    const { label, line1, city, state, pincode, is_default } = a;
    this.draft = { label, line1, city, state, pincode, is_default };
    this.editing.set(true);
  }
  async save() {
    if (this.busy()) return;
    this.busy.set(true);
    try {
      const id = this.editingId();
      await this.api.request(
        id ? 'PUT' : 'POST',
        id ? '/addresses/' + id : '/addresses',
        this.draft,
      );
      this.editing.set(false);
      this.store.toast('Address saved.');
      await this.load();
    } catch (e) {
      this.store.handle(e);
    } finally {
      this.busy.set(false);
    }
  }
  async remove(a: Address) {
    if (this.busy() || !window.confirm('Delete the ' + a.label + ' address?'))
      return;
    this.busy.set(true);
    try {
      await this.api.request('DELETE', '/addresses/' + a.id);
      this.store.toast('Address deleted.');
      await this.load();
    } catch (e) {
      this.store.handle(e);
    } finally {
      this.busy.set(false);
    }
  }
}
