import { Routes, CanActivateFn, Router } from '@angular/router';
import { inject } from '@angular/core';
import { Store } from './core/store';
const signedIn: CanActivateFn = async (_route, state) => {
  const s = inject(Store);
  const r = inject(Router);
  await s.initialized;
  return s.account()
    ? true
    : r.createUrlTree(['/login'], { queryParams: { next: state.url } });
};
export const routes: Routes = [
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./features/home/home').then((x) => x.HomePage),
  },
  {
    path: 'catalog',
    loadComponent: () =>
      import('./features/catalog/catalog').then((x) => x.CatalogPage),
  },
  {
    path: 'product/:id',
    loadComponent: () =>
      import('./features/product/product').then((x) => x.ProductPage),
  },
  {
    path: 'compare',
    loadComponent: () =>
      import('./features/compare/compare').then((x) => x.ComparePage),
  },
  {
    path: 'login',
    data: { mode: 'login' },
    loadComponent: () => import('./features/auth/auth').then((x) => x.AuthPage),
  },
  {
    path: 'register',
    data: { mode: 'register' },
    loadComponent: () => import('./features/auth/auth').then((x) => x.AuthPage),
  },
  {
    path: 'login-otp',
    data: { mode: 'otp' },
    loadComponent: () => import('./features/auth/auth').then((x) => x.AuthPage),
  },
  {
    path: 'reset-password',
    data: { mode: 'reset' },
    loadComponent: () => import('./features/auth/auth').then((x) => x.AuthPage),
  },
  {
    path: 'account',
    canActivate: [signedIn],
    loadComponent: () =>
      import('./features/account/account').then((x) => x.AccountPage),
  },
  {
    path: 'addresses',
    canActivate: [signedIn],
    loadComponent: () =>
      import('./features/account/account').then((x) => x.AddressesPage),
  },
  {
    path: 'cart',
    loadComponent: () => import('./features/cart/cart').then((x) => x.CartPage),
  },
  {
    path: 'wishlist',
    loadComponent: () =>
      import('./features/cart/wishlist').then((x) => x.WishlistPage),
  },
  {
    path: 'checkout',
    canActivate: [signedIn],
    loadComponent: () =>
      import('./features/cart/checkout').then((x) => x.CheckoutPage),
  },
  {
    path: 'orders',
    canActivate: [signedIn],
    loadComponent: () =>
      import('./features/orders/orders').then((x) => x.OrdersPage),
  },
  {
    path: 'orders/:id',
    canActivate: [signedIn],
    loadComponent: () =>
      import('./features/orders/orders').then((x) => x.OrderDetailPage),
  },
  { path: '**', redirectTo: '' },
];
