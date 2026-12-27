import { Component, effect, inject, signal, untracked } from '@angular/core';
import { CurrencyPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Api, Product, errorMessage } from '../../core/api';
import { Store } from '../../core/store';
import { Photo } from '../../shared/photo';
interface Recommendation extends Product {
  reason: string;
}
interface Message {
  role: 'user' | 'assistant';
  text: string;
  products: Recommendation[];
}
interface ChatResponse {
  messages: Message[];
}
@Component({
  selector: 'sw-chat',
  imports: [FormsModule, RouterLink, CurrencyPipe, Photo],
  templateUrl: './chat.html',
})
export class Chat {
  api = inject(Api);
  store = inject(Store);
  open = signal(false);
  available = signal(false);
  loading = signal(false);
  sending = signal(false);
  error = signal('');
  messages = signal<Message[]>([]);
  draft = '';
  suggestions = [
    'Best headphones under ₹2,000',
    'Compare gaming mice',
    'What is the return policy?',
  ];
  private generation = 0;
  constructor() {
    effect(() => {
      const opened = this.open();
      const ready = this.store.authReady();
      this.store.account()?.user_id;
      untracked(() => {
        ++this.generation;
        this.messages.set([]);
        this.available.set(false);
        this.sending.set(false);
        this.draft = '';
        if (opened && ready) void this.reload();
      });
    });
  }
  toggle() {
    this.open.update((x) => !x);
  }
  async reload() {
    const g = ++this.generation;
    this.loading.set(true);
    this.error.set('');
    try {
      const s = await this.api.get<{
        available: boolean;
        message: string;
      }>('/chat/status');
      const h = await this.api.get<ChatResponse>('/chat');
      if (g !== this.generation) return;
      this.available.set(s.available);
      this.messages.set(h.messages);
      if (!s.available) this.error.set(s.message);
      this.scroll();
    } catch (e) {
      if (g === this.generation) {
        this.available.set(false);
        this.error.set(errorMessage(e));
      }
    } finally {
      if (g === this.generation) this.loading.set(false);
    }
  }
  async send(raw: string) {
    const message = raw.trim();
    if (!message || !this.available() || this.loading() || this.sending())
      return;
    const g = this.generation;
    this.sending.set(true);
    this.error.set('');
    try {
      const h = await this.api.request<ChatResponse>('POST', '/chat/message', {
        message,
      });
      if (g === this.generation) {
        this.messages.set(h.messages);
        this.draft = '';
        this.scroll();
      }
    } catch (e) {
      if (g === this.generation) this.error.set(errorMessage(e));
    } finally {
      if (g === this.generation) this.sending.set(false);
    }
  }
  async clear() {
    if (
      this.sending() ||
      this.loading() ||
      !window.confirm('Clear this conversation?')
    )
      return;
    const g = this.generation;
    this.loading.set(true);
    try {
      await this.api.request('DELETE', '/chat');
      if (g === this.generation) {
        this.messages.set([]);
        this.error.set('');
      }
    } catch (e) {
      if (g === this.generation) this.error.set(errorMessage(e));
    } finally {
      if (g === this.generation) this.loading.set(false);
    }
  }
  private scroll() {
    requestAnimationFrame(() => {
      const c = document.querySelector('.assistant-conversation');
      if (c) {
        const turns = c.querySelectorAll('.assistant-message');
        const last = turns.item(turns.length - 1) as HTMLElement | null;
        if (last) last.scrollIntoView({ block: 'start', behavior: 'instant' });
        else c.scrollTop = 0;
      }
    });
  }
}
