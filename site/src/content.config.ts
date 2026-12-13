import { defineCollection } from "astro:content";
import { file } from "astro/loaders";
import { z } from "astro/zod";

const noticias = defineCollection({
  loader: file("data/news.json"),
  schema: z.object({
    item_id: z.string(),
    provider: z.string(),
    source: z.string(),
    source_name: z.string(),
    url: z.url(),
    published_at: z.coerce.date(),
    title_en: z.string(),
    title: z.string(),
    summary: z.string(),
    key_points: z.array(z.string()),
    services: z.array(z.string()),
    regions: z.array(z.object({ code: z.string(), name: z.string() })),
    model_id: z.string(),
    prompt_version: z.string(),
  }),
});

export const collections = { noticias };
