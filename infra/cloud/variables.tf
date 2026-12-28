variable "release" {
  description = "Набор параметров из versions/"
  type        = string
  validation {
    condition     = contains(["v1", "v2"], var.release)
    error_message = "Допустимы только v1 и v2."
  }
}

variable "folder_id" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{20}$", var.folder_id))
    error_message = "Введите ID каталога Yandex Cloud."
  }
}

variable "image_id" {
  description = "Фиксированный ID публичного Ubuntu 24.04 LTS x86_64"
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]{20}$", var.image_id))
    error_message = "Введите ID Ubuntu 24.04 из каталога standard-images."
  }
}

variable "zone" {
  type    = string
  default = "ru-central1-a"
}

variable "ssh_public_key" {
  type = string
  validation {
    condition     = can(regex("^ssh-ed25519 [A-Za-z0-9+/]{68}( [^\\r\\n]*)?$", trimspace(var.ssh_public_key)))
    error_message = "Нужен однострочный открытый ключ оператора Ed25519."
  }
}

variable "operator_cidr" {
  description = "Только внешний IPv4 оператора с маской /32"
  type        = string
  validation {
    condition     = can(cidrnetmask(var.operator_cidr)) && endswith(var.operator_cidr, "/32")
    error_message = "Укажите один IPv4 с маской /32."
  }
}

variable "bootstrap_user_data" {
  description = "Параметры cloud-init для каждого узла. Только открытые ключи."
  type        = map(string)
  default     = {}
}
