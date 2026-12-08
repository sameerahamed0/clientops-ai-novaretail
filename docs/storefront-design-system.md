# NovaRetail Liquid Commerce Design System

## Color Tokens & Surfaces
- **Light Theme:** Warm ivory canvas (`hsl(36 25% 98%)`), high-contrast slate ink (`hsl(226 30% 11%)`), translucent glass cards (`rgba(255,255,255,0.72)` + `backdrop-filter: blur(18px)`).
- **Dark Theme:** Deep charcoal obsidian (`hsl(230 25% 6%)`), crisp light foreground (`hsl(220 20% 96%)`), dark frosted surfaces (`rgba(17,19,28,0.68)`).
- **Accents:** Electric Violet (`#7C3AED`) paired with Soft Sky Blue (`#38BDF8`) and subtle radial ambient gradients.

## Typography
- **Display:** `Space Grotesk` for editorial headings, prices, and brand wordmark.
- **Body & UI:** `Plus Jakarta Sans` for crisp product labels, specifications, and form inputs.

## Motion Language (`src/components/ui/liquid.tsx`)
- `LiquidReveal`: Scroll-triggered viewport reveal (`y: 18 -> 0`, `duration: 0.45s`).
- `LiquidButton`: Tactile micro-scale (`1.02` hover / `0.98` press) pill CTAs.
- `GlassCard`: Subtle `y: -4` hover elevation.
- All animations honor `framer-motion`'s `useReducedMotion()` hook.
