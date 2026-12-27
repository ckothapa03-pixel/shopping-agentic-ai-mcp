import { Component, ElementRef, effect, inject, signal, untracked, viewChild } from '@angular/core';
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
  host: { '(document:keydown.escape)': 'close()' },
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
  pendingMessage = signal('');
  private conversation = viewChild<ElementRef<HTMLElement>>('conversation');
  private launcher = viewChild<ElementRef<HTMLElement>>('launcher');
  private panel = viewChild<ElementRef<HTMLElement>>('panel');
  private initialized = false;
  draft = '';
  suggestions = [
    'Best headphones under ₹2,000',
    'Compare gaming mice',
    'What is the return policy?',
  ];
  private generation = 0;
  constructor() {
    // Reset the private conversation only on a session change, not on hide/show.
    effect(() => {
      const ready = this.store.authReady();
      this.store.account()?.user_id;
      untracked(() => {
        ++this.generation;
        this.initialized = false;
        this.messages.set([]);
        this.available.set(false);
        this.loading.set(false);
        this.sending.set(false);
        this.pendingMessage.set('');
        this.error.set('');
        this.draft = '';
        if (this.open() && ready) void this.reload();
      });
    });
  }
  toggle() {
    this.open.update((x) => !x);
    if (this.open()) {
      requestAnimationFrame(() => this.panel()?.nativeElement.focus({preventScroll:true}));
      if (this.store.authReady() && !this.initialized && !this.loading() && !this.sending()) {
        void this.reload();
      } else {
        this.scroll();
      }
    } else {
      requestAnimationFrame(() => this.launcher()?.nativeElement.focus({preventScroll:true}));
    }
  }
  close() {
    if (this.open()) this.toggle();
  }
  quantity(id: number) {
    return this.store.cart().find(line => line.product_id === id)?.quantity ?? 0;
  }
  async reload() {
    if (this.sending() || this.loading()) return;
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
      this.initialized = true;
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
    this.pendingMessage.set(message);
    this.draft = '';
    this.error.set('');
    this.scroll();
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
      if (g === this.generation) {
        this.error.set(errorMessage(e));
        this.draft = message;
      }
    } finally {
      if (g === this.generation) {
        this.pendingMessage.set('');
        this.sending.set(false);
      }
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
      const c = this.conversation()?.nativeElement;
      if (!c) return;
      const turns = c.querySelectorAll<HTMLElement>('.assistant-message');
      const last = turns.item(turns.length - 1);
      if (last) {
        // Scroll only the conversation, never the catalog underneath.
        c.scrollTop += last.getBoundingClientRect().top - c.getBoundingClientRect().top - 8;
      } else {
        c.scrollTop = 0;
      }
    });
  }
}
