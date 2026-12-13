import rss from "@astrojs/rss";
import type { APIContext } from "astro";
import { enlace, todasLasNoticias } from "../lib/noticias";

const LIMITE = 50;

export async function GET(context: APIContext) {
  const noticias = (await todasLasNoticias()).slice(0, LIMITE);
  return rss({
    title: "Noticias en la nube",
    description:
      "Los anuncios oficiales de los proveedores cloud, resumidos en español y con el enlace a la fuente.",
    site: context.site ?? "https://noticias.enlanube.dev",
    items: noticias.map((noticia) => ({
      title: noticia.data.title,
      pubDate: noticia.data.published_at,
      description: noticia.data.summary,
      link: enlace(noticia),
      categories: [noticia.data.provider, ...noticia.data.services],
    })),
    customData: "<language>es</language>",
  });
}
