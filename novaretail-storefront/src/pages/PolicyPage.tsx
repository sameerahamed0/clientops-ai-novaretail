import React from "react";
import { GlassCard } from "@/components/ui/liquid";

const CONTENT: Record<string, { title: string; body: string[] }> = {
  shipping: {
    title: "Shipping Policy",
    body: [
      "Orders placed Monday–Friday before 2:00 PM EST are dispatched the same business day.",
      "Standard Ground Shipping (4–6 business days) is complimentary on orders $75 or more; otherwise $7.99.",
      "Express Two-Day Shipping is $18.99 and Next-Day Priority is $29.99.",
    ],
  },
  refund: {
    title: "Refund & Return Policy",
    body: [
      "Orders that have not shipped are eligible for immediate cancellation and a 100% full refund.",
      "Delivered items in original condition may be returned within 30 calendar days.",
      "Damaged, defective, or incorrect items qualify for a prepaid return label and full refund or free replacement.",
    ],
  },
  about: {
    title: "About NovaRetail",
    body: [
      "NovaRetail curates design-forward electronics, architectural fashion, intelligent home goods, and botanical care.",
      "Our storefront integrates natively with ClientOps AI for real-time inventory accuracy, grounded policy guidance, and human-approved customer support.",
    ],
  },
  privacy: {
    title: "Privacy Policy",
    body: [
      "Customer authentication uses bcrypt password hashing and short-lived JWT access tokens.",
      "Payment metadata is handled in sandbox mode without storing full card numbers or CVV codes.",
    ],
  },
  terms: {
    title: "Terms of Service",
    body: [
      "All product prices and stock availability are validated server-side prior to order confirmation.",
      "Promotional codes such as NOVA10 and LIQUID15 apply only during active campaign periods.",
    ],
  },
};

export function PolicyPage({ topic }: { topic: string }) {
  const data = CONTENT[topic] || CONTENT.about;
  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12">
      <GlassCard className="p-8 space-y-4">
        <h1 className="font-display text-3xl font-bold">{data.title}</h1>
        <div className="space-y-3 text-sm text-muted-foreground leading-relaxed">
          {data.body.map((p, idx) => (
            <p key={idx}>{p}</p>
          ))}
        </div>
      </GlassCard>
    </div>
  );
}
