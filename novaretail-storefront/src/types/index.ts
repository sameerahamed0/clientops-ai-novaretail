export interface StoreProduct {
  id: string;
  sku: string;
  name: string;
  category: string;
  price: number;
  original_price: number | null;
  discount_percent: number | null;
  stock_qty: number;
  is_active: boolean;
  description: string;
  image_url: string;
  gallery: string[];
  specs: Record<string, string>;
  variants: string[];
  rating: number | null;
  review_count: number;
  is_featured: boolean;
  is_new_arrival: boolean;
  created_at: string | null;
}

export interface CatalogResponse {
  items: StoreProduct[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CategorySummary {
  name: string;
  count: number;
  image_url: string;
}

export interface CartEstimateItem {
  product_id: string;
  cart_item_id?: string;
  sku: string;
  name: string;
  variant: string;
  qty: number;
  unit_price: number;
  line_total: number;
  image_url: string;
  stock_qty: number;
}

export interface CartEstimate {
  items: CartEstimateItem[];
  subtotal: number;
  discount_code: string | null;
  discount_amount: number;
  shipping_cost: number;
  total: number;
  delivery_method: "standard" | "express" | "priority";
  delivery_label?: string;
  estimated_days?: number;
  stock_errors: string[];
}

export interface CustomerUser {
  id: string;
  organization_id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface CustomerAddress {
  id: string;
  label: string;
  full_name: string;
  phone: string;
  line1: string;
  line2: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  is_default: boolean;
}

export interface StoreOrder {
  id: string;
  order_number: string;
  order_status: string;
  payment_status: string;
  shipping_status: string;
  carrier: string | null;
  tracking_number: string | null;
  subtotal_amount: number;
  shipping_cost: number;
  discount_code: string | null;
  discount_amount: number;
  total_amount: number;
  delivery_method: string;
  shipping_address: Record<string, string>;
  items: Array<{
    product_id?: string;
    sku: string;
    name: string;
    variant?: string;
    qty: number;
    unit_price?: number;
    price?: number;
    line_total?: number;
    image_url?: string;
  }>;
  ordered_at: string | null;
  estimated_delivery_at: string | null;
}

export interface StoreSupportTicket {
  id: string;
  ticket_number: string;
  subject: string;
  description: string;
  category: string;
  priority: string;
  status: string;
  order_reference: string | null;
  resolution_notes: string | null;
  approved_responses: Array<{ id: string; response: string; reviewed_at: string | null }>;
  created_at: string;
  updated_at: string;
}

export interface AIChatResponse {
  reply: string;
  products: Array<{
    id: string;
    sku: string;
    name: string;
    category: string;
    price: number;
    stock_qty: number;
    rating: number | null;
    image_url: string;
  }>;
  citations: Array<{
    marker: string;
    filename: string;
    source_location: string;
    excerpt: string;
  }>;
  order: {
    order_number: string;
    order_status: string;
    payment_status: string;
    shipping_status: string;
    carrier: string | null;
    tracking_number: string | null;
    total_amount: number;
  } | null;
  actions: Array<{ type: string; label: string; to: string }>;
  requires_auth_for_orders: boolean;
}
