# ADR 0001: OpenTofu como IaC

- **Estado:** aceptada
- **Fecha:** 2026-12-10

## Contexto
La infraestructura vive en AWS (pipeline y hosting), pero el DNS está en Cloudflare. enlanube es una marca cloud agnóstica, con planes de sumar fuentes y posiblemente recursos en Azure o GCP.

## Decisión
Usar **OpenTofu** (`tofu`) con los providers `hashicorp/aws` y `cloudflare/cloudflare`, servidos desde `registry.opentofu.org`.

- El state vive en S3, con el lockfile nativo (`use_lockfile = true`) y sin tabla DynamoDB.
- Hay dos roots: `infra/bootstrap`, que se aplica localmente, e `infra/envs/prod`, que aplica CI con plan, aprobación manual y apply en jobs separados.
- Los archivos de plan que viajan entre jobs van cifrados con la plan encryption nativa de OpenTofu.
- Versiones: las últimas estables, fijadas en `required_version` y en el lockfile `.terraform.lock.hcl`.

## Alternativas
- **Terraform (HashiCorp)**: tiene la misma sintaxis, pero su licencia es BSL. OpenTofu es open source (MPL 2.0, Linux Foundation) y trae cifrado nativo de state y plan.
- **AWS CDK**: más nativo de AWS, pero dejaría fuera a Cloudflare o exigiría una segunda herramienta.

## Consecuencias
- Una sola herramienta para AWS y Cloudflare, y un camino directo a otras nubes.
- El provider de Cloudflare necesita un API token, que es la única credencial de larga duración del proyecto. Se acota a la zona `enlanube.dev`.
- Los lockfiles apuntan a `registry.opentofu.org`. Usar el binario `terraform` sobre este repo no está soportado.
