import { type CollectionEntry, getCollection } from "astro:content";
import { clasificar, type Estado, estado, TEMAS, type Tema } from "./temas";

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

export interface Proveedor {
  clave: string;
  nombre: string;
  color: string;
}

export interface Conteo<T> {
  item: T;
  total: number;
}

export const POR_PAGINA = 20;
const ZONA = "UTC";
const PROVEEDORES: Record<string, Omit<Proveedor, "clave">> = {
  aws: { nombre: "AWS", color: "#FF9900" },
  azure: { nombre: "Azure", color: "#0078D4" },
  gcp: { nombre: "Google Cloud", color: "#4285F4" },
};
const COLOR_NEUTRO = "#94A3B8";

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
const formatoHora = new Intl.DateTimeFormat("es", {
  timeZone: ZONA,
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});
const formatoCorto = new Intl.DateTimeFormat("es", {
  timeZone: ZONA,
  day: "numeric",
  month: "short",
  year: "numeric",
});
const FIN_DE_ORACION = /(?<!\b\p{Lu})[.!?](?=\s)/gu;

export function proveedor(clave: string): Proveedor {
  const conocido = PROVEEDORES[clave];
  return {
    clave,
    nombre: conocido?.nombre ?? clave.toUpperCase(),
    color: conocido?.color ?? COLOR_NEUTRO,
  };
}

export function nombreProveedor(clave: string): string {
  return proveedor(clave).nombre;
}

export function temaDe(noticia: Noticia): Tema | undefined {
  return clasificar(noticia.data);
}

export function estadoDe(noticia: Noticia): Estado | undefined {
  return estado(noticia.data);
}

export function conteoProveedores(noticias: Noticia[]): Conteo<Proveedor>[] {
  const totales = new Map<string, number>();
  for (const noticia of noticias) {
    totales.set(noticia.data.provider, (totales.get(noticia.data.provider) ?? 0) + 1);
  }
  return [...totales]
    .map(([clave, total]) => ({ item: proveedor(clave), total }))
    .sort((a, b) => b.total - a.total || a.item.nombre.localeCompare(b.item.nombre));
}

export function conteoTemas(noticias: Noticia[]): Conteo<Tema>[] {
  const totales = new Map<Tema, number>();
  for (const noticia of noticias) {
    const tema = temaDe(noticia);
    if (tema) {
      totales.set(tema, (totales.get(tema) ?? 0) + 1);
    }
  }
  return TEMAS.filter((tema) => totales.has(tema)).map((tema) => ({
    item: tema,
    total: totales.get(tema) ?? 0,
  }));
}

export function hora(fecha: Date): string {
  return `${formatoHora.format(fecha)} UTC`;
}

export function fechaCorta(fecha: Date): string {
  return formatoCorto.format(fecha).replaceAll(".", "");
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
