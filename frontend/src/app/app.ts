import { Component, inject, signal } from '@angular/core';
import {
  Router,
  RouterLink,
  RouterLinkActive,
  RouterOutlet,
  NavigationEnd,
} from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Store } from './core/store';
import { Chat } from './features/chat/chat';
@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, FormsModule, Chat],
  templateUrl: './app.html',
})
export class App {
  store = inject(Store);
  router = inject(Router);
  query = '';
  constructor() {
    this.router.events.subscribe((e) => {
      if (e instanceof NavigationEnd) {
        this.query =
          this.router.parseUrl(e.urlAfterRedirects).queryParams['q'] ?? '';
      }
    });
  }
  search() {
    void this.router.navigate(['/catalog'], {
      queryParams: { q: this.query.trim() || null },
    });
  }
}
