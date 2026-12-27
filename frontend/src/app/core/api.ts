import { Injectable, inject } from '@angular/core';
import {
  HttpClient,
  HttpErrorResponse,
  HttpParams,
} from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
export interface Product {
  id: number;
  sku: string;
  name: string;
  description: string | null;
  price: number;
  mrp: number;
  stock: number;
  rating_avg: number;
  rating_count: number;
  category: string;
  brand: string;
}
export interface Catalog {
  items: Product[];
  total: number;
  limit: number;
  offset: number;
}
export interface Facets {
  categories: string[];
  brands: string[];
  price_bounds: [number, number] | null;
}
export interface Account {
  user_id: string;
  email: string;
  full_name: string;
}
export interface CartLine {
  product_id: number;
  quantity: number;
  product: Product | null;
}
export interface AddressInput {
  label: string;
  line1: string;
  city: string;
  state: string;
  pincode: string;
  is_default: boolean;
}
export interface Address extends AddressInput {
  id: number;
  user_id: string;
}
export interface Quote {
  token: string;
  expires_at: number;
  address: Address;
  cart: CartLine[];
  subtotal: string;
  discount: string;
  shipping_fee: string;
  total: string;
  payment_method: 'COD';
}
export interface Order {
  id: number;
  user_id: string;
  address_id: number | null;
  status: string;
  payment_method: string;
  coupon_code: string | null;
  subtotal: number;
  discount: number;
  shipping_fee: number;
  total: number;
  created_at: string;
}
export interface OrderItem {
  id: number;
  product_id: number;
  name: string | null;
  sku: string | null;
  quantity: number;
  unit_price: number;
}
export interface OrderDetail {
  historical_snapshot: boolean;
  order: Order;
  items: OrderItem[];
  address: Address | null;
}
export interface Confirmation {
  order_id: number;
  subtotal: number;
  discount: number;
  shipping_fee: number;
  total: number;
  status: string;
}
export function errorMessage(e: unknown): string {
  if (e instanceof HttpErrorResponse) {
    if (e.status === 0 || e.status === 502 || e.status === 504)
      return 'Cannot connect to Shopwise. Check that the backend is running on port 8000.';
    if (e.status === 401)
      return 'Sign in to continue, or double-check your email and password.';
    if (e.status === 429)
      return 'Too many requests. Please wait and try again.';
    if (typeof e.error?.detail === 'string') return e.error.detail;
    return 'The request could not be completed. Please try again.';
  }
  return e instanceof Error ? e.message : 'Something went wrong.';
}
@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);
  request<T>(
    method: string,
    path: string,
    body?: unknown,
    params?: Record<string, string | number | boolean | null | undefined>,
  ): Promise<T> {
    let query = new HttpParams();
    for (const [k, v] of Object.entries(params ?? {})) {
      if (v !== undefined && v !== null && v !== '')
        query = query.set(k, String(v));
    }
    return firstValueFrom(
      this.http.request<T>(method, '/api/v1' + path, {
        body,
        params: query,
        withCredentials: true,
        headers: { 'X-Shopwise-Request': '1' },
      }),
    );
  }
  get<T>(
    path: string,
    params?: Record<string, string | number | boolean | null | undefined>,
  ) {
    return this.request<T>('GET', path, undefined, params);
  }
}
