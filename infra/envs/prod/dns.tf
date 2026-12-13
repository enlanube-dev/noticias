provider "cloudflare" {}

data "cloudflare_zone" "main" {
  filter = {
    name = var.zone_name
  }
}

resource "aws_acm_certificate" "site" {
  domain_name       = local.site_domain
  validation_method = "DNS"

  tags = {
    component = "site"
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "cloudflare_dns_record" "certificate_validation" {
  for_each = {
    for option in aws_acm_certificate.site.domain_validation_options : option.domain_name => option
  }

  zone_id = data.cloudflare_zone.main.id
  name    = trimsuffix(each.value.resource_record_name, ".")
  type    = each.value.resource_record_type
  content = trimsuffix(each.value.resource_record_value, ".")
  ttl     = 60
  proxied = false
  comment = "Validación ACM de ${local.site_domain} (OpenTofu, ${var.github_repo})"
}

resource "aws_acm_certificate_validation" "site" {
  certificate_arn         = aws_acm_certificate.site.arn
  validation_record_fqdns = [for record in cloudflare_dns_record.certificate_validation : record.name]
}

resource "cloudflare_dns_record" "site" {
  zone_id = data.cloudflare_zone.main.id
  name    = local.site_domain
  type    = "CNAME"
  content = module.site.distribution_domain_name
  ttl     = 300
  proxied = false
  comment = "CloudFront de ${local.site_domain} (OpenTofu, ${var.github_repo})"
}

resource "cloudflare_dns_record" "redirect" {
  for_each = toset(var.redirect_subdomains)

  zone_id = data.cloudflare_zone.main.id
  name    = "${each.value}.${var.zone_name}"
  type    = "AAAA"
  content = "100::"
  ttl     = 1
  proxied = true
  comment = "Solo redirección 301 a ${local.site_domain} (OpenTofu, ${var.github_repo})"
}

resource "cloudflare_ruleset" "redirects" {
  zone_id     = data.cloudflare_zone.main.id
  name        = "Redirecciones de ${var.zone_name}"
  description = "Single Redirects administradas por OpenTofu (${var.github_repo})."
  kind        = "zone"
  phase       = "http_request_dynamic_redirect"

  rules = [
    for subdomain in var.redirect_subdomains : {
      ref         = "${subdomain}_to_${var.site_subdomain}"
      description = "${subdomain}.${var.zone_name} a ${local.site_domain}"
      expression  = "(http.host eq \"${subdomain}.${var.zone_name}\")"
      action      = "redirect"
      enabled     = true
      action_parameters = {
        from_value = {
          status_code           = 301
          preserve_query_string = true
          target_url = {
            expression = "concat(\"https://${local.site_domain}\", http.request.uri.path)"
          }
        }
      }
    }
  ]
}
