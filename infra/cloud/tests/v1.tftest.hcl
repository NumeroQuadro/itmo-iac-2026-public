mock_provider "yandex" {}
variables {
  release        = "v1"
  folder_id      = "testcatalog000000000"
  image_id       = "testimage00000000000"
  ssh_public_key = "ssh-ed25519 AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA test-only"
  operator_cidr  = "203.0.113.5/32"
}

run "v1_two_nodes" {
  command = apply
  assert {
    condition     = toset(keys(output.machines)) == toset(["cp", "worker"]) && alltrue([for n in values(output.machines) : n.cores == 2 && n.memory == 2 && startswith(n.name, "itmo-v1-")])
    error_message = "Нужны две ВМ v1 по 2 vCPU и 2 ГиБ."
  }
  assert {
    condition     = output.machines.cp.node_ip == "10.201.0.10" && output.machines.worker.node_ip == "10.201.0.11"
    error_message = "Адреса нод v1 не совпадают с инвентарём."
  }
  assert {
    condition     = length(yandex_vpc_security_group.lab.ingress) == 2 && alltrue([for r in yandex_vpc_security_group.lab.ingress : r.protocol == "TCP" ? (r.port == 22 && one(r.v4_cidr_blocks) == var.operator_cidr) : (r.protocol == "ANY" && r.predefined_target == "self_security_group")])
    error_message = "Разрешены только SSH с адреса оператора и трафик внутри группы."
  }
}

run "reject_public_ssh" {
  command = plan
  variables { operator_cidr = "0.0.0.0/0" }
  expect_failures = [var.operator_cidr]
}

run "reject_invalid_key" {
  command = plan
  variables { ssh_public_key = "wrong-key-format" }
  expect_failures = [var.ssh_public_key]
}
