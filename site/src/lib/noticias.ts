import { type CollectionEntry, getCollection } from "astro:content";

export type Noticia = CollectionEntry<"noticias">;

export interface Dia {
  clave: string;
  fecha: Date;
  noticias: Noticia[];
}

export interface Pagina {
  numero: number;
  total: number;
  noticias: Noticia[];
}

export const POR_PAGINA = 20;
const ZONA = "UTC";
const PROVEEDORES: Record<string, string> = {
  aws: "AWS",
  azure: "Azure",
  gcp: "Google Cloud",
};

const formatoDia = new Intl.DateTimeFormat("es", { timeZone: ZONA, day: "numeric" });
const formatoMes = new Intl.DateTimeFormat("es", { timeZone: ZONA, month: "short" });
const formatoSemana = new Intl.DateTimeFormat("es", { timeZone: ZONA, weekday: "long" });
const formatoCompleto = new Intl.DateTimeFormat("es", {
  timeZone: ZONA,
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
});
const FIN_DE_ORACION = /(?<!\b\p{Lu})[.!?](?=\s)/gu;

export function nombreProveedor(id: string): string {
  return PROVEEDORES[id] ?? id.toUpperCase();
}

export async function todasLasNoticias(): Promise<Noticia[]> {
  const noticias = await getCollection("noticias");
  return noticias.sort(
    (a, b) =>
      b.data.published_at.getTime() - a.data.published_at.getTime() || a.id.localeCompare(b.id),
  );
}

export function enlace(noticia: Noticia): string {
  return `/noticias/${noticia.id}/`;
}

export function claveDia(fecha: Date): string {
  return fecha.toISOString().slice(0, 10);
}

export function partesFecha(fecha: Date) {
  return {
    numero: formatoDia.format(fecha),
    mes: formatoMes.format(fecha).replace(".", ""),
    semana: formatoSemana.format(fecha),
    completa: formatoCompleto.format(fecha),
    iso: claveDia(fecha),
  };
}

export function agruparPorDia(noticias: Noticia[]): Dia[] {
  const dias: Dia[] = [];
  for (const noticia of noticias) {
    const clave = claveDia(noticia.data.published_at);
    const ultimo = dias.at(-1);
    if (ultimo?.clave === clave) {
      ultimo.noticias.push(noticia);
    } else {
      dias.push({ clave, fecha: noticia.data.published_at, noticias: [noticia] });
    }
  }
  return dias;
}

export function extracto(texto: string, maximo = 240): string {
  if (texto.length <= maximo) {
    return texto;
  }
  const inicio = texto.slice(0, maximo);
  const finales = [...inicio.matchAll(FIN_DE_ORACION)];
  const ultimo = finales.at(-1);
  if (ultimo?.index !== undefined && ultimo.index > maximo / 3) {
    return inicio.slice(0, ultimo.index + 1);
  }
  return `${inicio.slice(0, inicio.lastIndexOf(" "))}…`;
}

export function paginar(noticias: Noticia[], tamano = POR_PAGINA): Pagina[] {
  const total = Math.max(1, Math.ceil(noticias.length / tamano));
  return Array.from({ length: total }, (_, indice) => ({
    numero: indice + 1,
    total,
    noticias: noticias.slice(indice * tamano, (indice + 1) * tamano),
  }));
}

export function urlPagina(base: string, numero: number): string {
  return numero === 1 ? base : `${base}pagina/${numero}/`;
}
