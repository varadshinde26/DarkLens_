"""Hand-authored supplementary examples (written by the DarkLens developer
assistant, NOT scraped from real sites).

* AUTHORED_TRAIN  - added to the TRAIN split only, to cover phrasings that the
                    public dataset lacks (esp. Confirmshaming, ~110 raw rows).
* CHALLENGE_SET   - disjoint, never used for training or model selection; a
                    small out-of-distribution sanity check.  It is NOT a
                    benchmark and its score must not be quoted as real-world
                    accuracy.
"""

_C = "Confirmshaming"
_S = "Scarcity"
_U = "Urgency"
_N = "Neutral"

AUTHORED_TRAIN = (
    [(t, _C) for t in [
        "No thanks, I prefer paying full price",
        "No, I don't want to save money",
        "No thanks, I don't like free shipping",
        "I'd rather miss out on this deal",
        "No, I'm not interested in saving 20%",
        "No thanks, I enjoy overpaying",
        "No, I don't care about my health",
        "Maybe later, I like missing great offers",
        "No thanks, I'll stay uninformed",
        "I don't want exclusive discounts",
        "No, I don't want to be a smart shopper",
        "No thanks, I hate good deals",
        "I'll pay full price, thanks",
        "No, I don't need to protect my order",
        "No thanks, I don't want to look my best",
        "Skip, I don't want to grow my business",
        "No, I'd rather not improve my life",
        "No thanks, I don't want free bonus content",
        "I don't want to save on my next order",
        "No thanks, I like losing money",
        "No, I don't want to receive special offers",
        "No thank you, I don't care about saving",
        "I'd rather pay more",
        "No, keep me unprotected",
        "No thanks, I'm happy being left behind",
        "Not now, I don't want smarter savings",
        "No, I don't want to be healthy",
        "No thanks, I don't want to win prizes",
        "I don't like saving time",
        "No, I prefer missing out",
        "No thanks, I'd rather not get rewards",
        "No, I don't want faster delivery",
        "Decline, I don't want the discount",
        "No thanks, I don't need more followers",
        "I'm fine with higher prices, no thanks",
        "No, I would rather lose my progress",
        "No thanks, I don't like being rewarded",
        "No, I don't want to learn new skills",
        "No thanks, I'm not into saving money",
        "Nope, I don't want the free gift",
    ]]
    + [(t, _N) for t in [
        "No thanks", "Cancel", "Decline invitation", "Not now", "Skip", "Close",
        "Maybe later", "Continue shopping", "Add to cart", "Buy now",
        "View details", "Remove item", "Save for later", "Proceed to checkout",
        "Sign in", "Create account", "Apply coupon", "Track your order",
        "Only available in blue and black", "Only for registered members",
        "Sale prices apply to select items", "Free returns within 30 days",
        "Limited warranty: two years", "Offer valid on orders above 999",
        "Orders ship within 2 business days", "Left sidebar navigation",
        "Turn left at the next junction", "Stock photo by the author",
        "Size guide and fit information", "Customer reviews and ratings",
        "Terms and conditions apply", "Delivery in 3 to 5 days",
        "Product description", "Frequently asked questions",
        "Discount codes cannot be combined", "Shipping and returns policy",
        "Opening hours: 9am to 6pm", "Contact our support team",
        "Newsletter archive", "Compare products", "Wishlist", "Gift cards",
        "Today's weather forecast", "Last updated yesterday",
        "Expires after 12 months of storage", "Limited edition print, signed",
        "The sale of goods act explained", "Remaining balance: 0",
        "Items left in the warehouse are counted weekly",
        "Hurry is a short story by the author",
    ]]
    + [(t, _S) for t in [
        "Only 2 left in stock", "Just 1 left - order soon", "Only 3 rooms left at this price",
        "Low stock: 4 remaining", "Selling fast, only a few left", "Almost gone!",
        "Last 2 items available", "Only 5 seats left at this fare", "Hurry, 1 piece left",
        "Limited availability - 3 units", "Only a few left in your size", "2 left, don't wait",
        "Just 6 tickets remaining", "Final few remaining", "Only 1 room left on our site",
        "Stock is running low", "Only 7 units in stock", "Only 2 spots left today",
        "Nearly sold out", "Last one in stock",
    ]]
    + [(t, _U) for t in [
        "Offer ends in 10:00", "Sale ends tonight at midnight", "Hurry, offer ends soon",
        "Deal expires in 05:32", "Only 2 hours left to order", "Last chance to save",
        "Flash sale ends in 3 hours", "Limited time offer - act now", "Ends today",
        "Order within 15 minutes for same-day shipping", "Time is running out",
        "Don't miss out, ends in 00:09:57", "Price goes up in 30 minutes",
        "This deal disappears at midnight", "Countdown: 01:15:00 left",
        "Final hours of the sale", "Book now, offer expires today", "Only today: free delivery",
        "Hurry! Sale ends in 24 hours", "Your cart will expire in 10:00 minutes",
    ]]
)

CHALLENGE_SET = (
    [(t, _C) for t in [
        "No, I'm okay with missing out on perks",
        "No thanks, I don't want to be rewarded",
        "I'd rather not save any money today",
        "No, I like paying extra for shipping",
        "Nah, I don't want to look good",
        "No thank you, I don't value my time",
        "I'll skip it, I enjoy wasting money",
        "No, I don't need a better deal",
    ]]
    + [(t, _S) for t in [
        "Hurry, only 2 pieces remain",
        "Just 3 left at this price",
        "Few items left in stock",
        "Last unit available",
        "Only 1 seat remains on this flight",
        "Selling out quickly - 5 left",
        "Low stock warning: 2 units",
        "Only a handful left",
    ]]
    + [(t, _U) for t in [
        "Sale ends in 02:30:00",
        "Offer valid for the next 20 minutes only",
        "Last day to grab this deal",
        "Hurry! Ends tonight",
        "Time left: 00:04:59",
        "Act now before the offer expires",
        "Only until midnight",
        "Deal ends in 1 hour",
    ]]
    + [(t, _N) for t in [
        "Add to wishlist", "Free delivery on orders above 499", "Read more",
        "Customer support is available 24/7", "Sort by price: low to high",
        "Return policy", "Men's running shoes", "Your order has shipped",
        "No thanks, I'll continue browsing", "Only cash and cards accepted",
        "Sale section", "Item left at the front desk",
    ]]
)
