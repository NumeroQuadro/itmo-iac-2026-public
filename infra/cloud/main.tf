# Тот же набор параметров использует локальная проверка на Mac.
locals {
  spec   = jsondecode(file("${path.module}/../../versions/${var.release}.json"))
  prefix = "itmo-${var.release}"
}

resource "yandex_vpc_network" "lab" {
  name = local.prefix
}

resource "yandex_vpc_subnet" "lab" {
  name           = local.prefix
  zone           = var.zone
  network_id     = yandex_vpc_network.lab.id
  v4_cidr_blocks = [local.spec.subnet]
}

resource "yandex_compute_instance" "node" {
  for_each    = local.spec.nodes
  name        = "${local.prefix}-${each.key}"
  hostname    = "${local.prefix}-${each.key}"
  platform_id = "standard-v3"
  zone        = var.zone
  labels      = { project = "itmo-iac", release = var.release }

  resources {
    cores         = each.value.cores
    memory        = each.value.memory
    core_fraction = 100
  }
  boot_disk {
    auto_delete = true
    initialize_params {
      image_id = var.image_id
      size     = 30
      type     = "network-hdd"
    }
  }
  network_interface {
    subnet_id          = yandex_vpc_subnet.lab.id
    ip_address         = cidrhost(local.spec.subnet, each.value.host)
    nat                = true
    security_group_ids = [yandex_vpc_security_group.lab.id]
  }
  metadata = {
    user-data = lookup(var.bootstrap_user_data, each.key, "#cloud-config\n${yamlencode({
      ssh_pwauth = false
      users = [{
        name                = "labops"
        shell               = "/bin/bash"
        sudo                = ["ALL=(ALL) NOPASSWD:ALL"]
        lock_passwd         = true
        ssh_authorized_keys = [trimspace(var.ssh_public_key)]
      }]
    })}")
  }
}
