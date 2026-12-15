# LeanTrace update video — facts, dimensions and scheduled publication

Target: approximately 2 minutes. Record the actual workspace with demonstration data. Public narration and captions are in English.

| Scene | Screen and action | Narration |
| --- | --- | --- |
| 1 | Open the Gold model designer. | Build facts and dimensions directly in LeanTrace. |
| 2 | Add dim_customer from customers. Select customer_id and country; choose customer_id as the unique key. | Start with a customer dimension. Select its attributes and unique key. |
| 3 | Add fact_sales from orders. Select customer_id, describe one row per customer and add a Sum of amount named revenue. | Define the sales fact table and calculate revenue at the customer level. |
| 4 | Connect fact_sales.customer_id to dim_customer.customer_id. | Connect each sale to its customer dimension. |
| 5 | Validate the model and preview both tables. | Preview the output and check keys and relationships before saving. |
| 6 | Save the enabled model with a 60-second schedule. Show the actual successful publication after the next scheduled run. Trim the waiting period and label the cut. | Save once. LeanTrace publishes the model automatically on its schedule. |
| 7 | Query the published tables with a join, grouped by country. Show FR 30 and MA 40. | Published facts and dimensions can be queried together. Here, revenue totals 30 for France and 40 for Morocco. |
| 8 | Show a real destination transfer and the same result in the BI tool, only after verifying them in this recording. | Read the published result from your configured destination in your BI tool. |
| 9 | Show the updated guide navigation, including email configuration. | Follow the guide from source setup to published results, notifications and daily operation. |

Recording review:

- Show the application area only, without the desktop, system menu bar or notifications.
- Use admin as the demonstration identity. Hide personal names, email addresses, credentials and infrastructure identifiers.
- Keep cloud and destination wording generic. Exclude internal engine and implementation details from captions and visible panels.
- Show scheduled publication as the main flow. Do not substitute a manual publication and label it automatic.
- Show validation, preview, save and actual publication as distinct actions.
- Keep the same model, data and totals throughout.
- A result in the LeanTrace SQL workspace is labelled as such; it is not a BI screenshot.
- Finish the BI scene only with an actual observed result. Do not use an old public-data screenshot as evidence for this model.
- Use readable zoom, short captions and deliberate pauses. Check the final exported video, including its first and last frames.

Suggested title: LeanTrace — Build Facts and Dimensions, Publish Automatically

## Recorded first version

The first recording covers the real model designer, validation, previews, saving the enabled schedule and querying the automatically published Gold tables. It uses isolated demonstration data with the actual model, publication and query services. The waiting period between saving and publication is cut and identified by the caption. The corrected export includes English narration using Samantha at the system default rate, matching the December 13 workflow video, with English captions embedded. Pauses in the picture are extended to fit the narration; the voice is not accelerated. The narrated export lasts 74 seconds. External BI reading is a separate scene; this version does not present the LeanTrace query workspace as an external BI tool.
