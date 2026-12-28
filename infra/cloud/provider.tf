terraform {
  required_version = ">= 1.9, < 2.0"
  backend "local" {}
  required_providers {
    yandex = {
      source  = "yandex-cloud/yandex"
      version = "0.266.0"
    }
  }
}

provider "yandex" {
  folder_id = var.folder_id
  zone      = var.zone
}
