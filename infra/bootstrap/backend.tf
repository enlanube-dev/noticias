terraform {
  backend "s3" {
    bucket       = "enlanube-noticias-tfstate"
    key          = "bootstrap/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}
