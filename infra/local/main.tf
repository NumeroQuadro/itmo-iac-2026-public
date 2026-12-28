# Локальная проверка на Apple Silicon. Только встроенный terraform_data.
terraform {
  backend "local" {}
  required_version = ">= 1.9, < 2.0"
}

variable "release" {
  type = string
  validation {
    condition     = contains(["v1", "v2"], var.release)
    error_message = "Select v1 or v2."
  }
}

locals {
  spec = jsondecode(file("${path.module}/../../versions/${var.release}.json"))
}

resource "terraform_data" "vm" {
  for_each = local.spec.nodes
  input = {
    name   = "${var.release}-${each.key}"
    cores  = each.value.cores
    memory = each.value.memory
  }
  triggers_replace = [each.value.cores, each.value.memory, filesha256("lima.yaml")]
  provisioner "local-exec" {
    command = "bash start.sh"
    environment = {
      VM  = self.input.name
      CPU = tostring(self.input.cores)
      RAM = tostring(self.input.memory)
    }
  }
}

output "machines" {
  value = { for name, vm in terraform_data.vm : name => vm.output }
}
