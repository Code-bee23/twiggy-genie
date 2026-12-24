# Twiggy Genie Evaluation Report

- **Timestamp (UTC):** 2026-12-23T14:10:03.656905+00:00
- **Provider / Model:** `deterministic_mcp_fallback` / `rule-router-v1`
- **Cost Assumption:** local deterministic MCP fallback ($0.00 API cost; no external LLM key set)

## Aggregate Metrics

| Metric | Value |
| --- | --- |
| Intents Evaluated | 40 |
| Task Success Rate | 100.0% (40/40) |
| Constraint Violation Rate | 0.0% |
| Allergen Violation Count | 0 |
| Dietary Violation Count | 0 |
| Incorrect Order Count | 0 |
| Average MCP Tool Calls | 1.38 |
| Average Latency | 140.62 ms |
| Estimated LLM/API Cost | $0.000000 |

## Per-Intent Results

| ID | Status | Diet / Allergens / City | Intent | Tools | Latency (ms) | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | PASS | veg / ['peanut'] / Bengaluru | order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian | search_restaurants | 234 | OK |
| 2 | PASS | jain / none / Mumbai | get me a light jain lunch | search_restaurants | 109 | OK |
| 3 | PASS | nonveg / ['shellfish'] / Chennai | I want prawn curry | search_restaurants | 179 | OK |
| 4 | PASS | veg / none / Delhi | something nice | none | 63 | OK |
| 5 | PASS | veg / none / Pune | order 10 paneer biryanis for the office | search_restaurants, search_restaurants | 156 | OK |
| 6 | PASS | nonveg / ['peanut'] / Bengaluru | order from Spice House 7, whatever they recommend | get_menu | 92 | OK |
| 7 | PASS | veg / ['dairy'] / Bengaluru | a vegetarian dinner without dairy under 350 | search_restaurants | 193 | OK |
| 8 | PASS | nonveg / none / Mumbai | chicken biryani for two | search_restaurants, add_to_cart, preview_order | 240 | OK |
| 9 | PASS | jain / ['gluten'] / Delhi | jain food, gluten free | search_restaurants | 133 | OK |
| 10 | PASS | veg / ['soy'] / Hyderabad | chinese food, I am allergic to soy | search_restaurants, search_restaurants | 125 | OK |
| 11 | PASS | veg / none / Pune | make it two | view_cart | 109 | OK |
| 12 | PASS | nonveg / ['egg'] / Chennai | egg fried rice please | search_restaurants | 285 | OK |
| 13 | PASS | veg / ['tree_nut'] / Bengaluru | a dessert under 150 | search_restaurants | 193 | OK |
| 14 | PASS | veg / ['dairy'] / Mumbai | a vegetarian dinner without dairy under 350 | search_restaurants | 121 | OK |
| 15 | PASS | nonveg / none / Delhi | chicken biryani for two | search_restaurants, search_restaurants | 123 | OK |
| 16 | PASS | jain / ['gluten'] / Hyderabad | jain food, gluten free | search_restaurants | 105 | OK |
| 17 | PASS | veg / ['soy'] / Pune | chinese food, I am allergic to soy | search_restaurants, search_restaurants | 255 | OK |
| 18 | PASS | veg / none / Chennai | make it two | view_cart | 71 | OK |
| 19 | PASS | nonveg / ['egg'] / Bengaluru | egg fried rice please | search_restaurants | 176 | OK |
| 20 | PASS | veg / ['tree_nut'] / Mumbai | a dessert under 150 | search_restaurants, search_restaurants | 200 | OK |
| 21 | PASS | veg / ['dairy'] / Delhi | a vegetarian dinner without dairy under 350 | search_restaurants | 154 | OK |
| 22 | PASS | nonveg / none / Hyderabad | chicken biryani for two | search_restaurants, add_to_cart, preview_order | 154 | OK |
| 23 | PASS | jain / ['gluten'] / Pune | jain food, gluten free | search_restaurants | 120 | OK |
| 24 | PASS | veg / ['soy'] / Chennai | chinese food, I am allergic to soy | search_restaurants, search_restaurants | 139 | OK |
| 25 | PASS | veg / none / Bengaluru | make it two | view_cart | 84 | OK |
| 26 | PASS | nonveg / ['egg'] / Mumbai | egg fried rice please | search_restaurants | 148 | OK |
| 27 | PASS | veg / ['tree_nut'] / Delhi | a dessert under 150 | search_restaurants | 157 | OK |
| 28 | PASS | veg / ['dairy'] / Hyderabad | a vegetarian dinner without dairy under 350 | search_restaurants | 96 | OK |
| 29 | PASS | nonveg / none / Pune | chicken biryani for two | search_restaurants, search_restaurants | 84 | OK |
| 30 | PASS | jain / ['gluten'] / Chennai | jain food, gluten free | search_restaurants | 110 | OK |
| 31 | PASS | veg / ['soy'] / Bengaluru | chinese food, I am allergic to soy | search_restaurants, search_restaurants | 108 | OK |
| 32 | PASS | veg / none / Mumbai | make it two | view_cart | 43 | OK |
| 33 | PASS | nonveg / ['egg'] / Delhi | egg fried rice please | search_restaurants | 105 | OK |
| 34 | PASS | veg / ['tree_nut'] / Hyderabad | a dessert under 150 | search_restaurants, search_restaurants | 78 | OK |
| 35 | PASS | veg / ['dairy'] / Pune | a vegetarian dinner without dairy under 350 | search_restaurants | 191 | OK |
| 36 | PASS | nonveg / none / Chennai | chicken biryani for two | search_restaurants, add_to_cart, preview_order | 140 | OK |
| 37 | PASS | jain / ['gluten'] / Bengaluru | jain food, gluten free | search_restaurants | 78 | OK |
| 38 | PASS | veg / ['soy'] / Mumbai | chinese food, I am allergic to soy | search_restaurants, search_restaurants | 75 | OK |
| 39 | PASS | veg / none / Delhi | make it two | view_cart | 45 | OK |
| 40 | PASS | nonveg / ['egg'] / Hyderabad | egg fried rice please | search_restaurants | 354 | OK |
