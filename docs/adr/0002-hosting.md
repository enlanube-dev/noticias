# ADR 0002: Hosting en S3 + CloudFront

- **Estado:** aceptada
- **Fecha:** 2026-12-10

## Contexto
El brief propone S3 + CloudFront, o Cloudflare Pages "para ahorrar". El sitio es estático y de bajo tráfico.

## Decisión
Usar **S3 (privado) + CloudFront con OAC**. El DNS queda en Cloudflare: un CNAME en modo *DNS only* y un certificado de ACM en `us-east-1` validado por DNS.

## Razones
- **No hay ahorro real con Pages.** CloudFront tiene free tier permanente (1 TB de transferencia y 10M requests al mes), y a este volumen ambas opciones cuestan unos USD 0.
- **Sin credenciales de larga duración para publicar.** El deploy usa solo OIDC hacia AWS. Pages necesitaría un API token de Cloudflare con permisos de deploy.
- **Coherencia y vitrina.** Todo el runtime queda en AWS, lo que sirve para el portafolio y AWS Community Builders.

## Consecuencias
- Hace falta una CloudFront Function para resolver `index.html` en subdirectorios.
- Las invalidaciones usan `/*`, que cuenta como una sola ruta; las primeras 1.000 rutas al mes son gratis.
- No hay previews por PR como en Pages. Si se necesitan, se pueden hacer después con un prefijo por PR.
