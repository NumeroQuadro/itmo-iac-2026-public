mock_provider "yandex" {}
variables {
  release        = "v2"
  folder_id      = "testcatalog000000000"
  image_id       = "testimage00000000000"
  ssh_public_key = "ssh-ed25519 AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA test-only"
  operator_cidr  = "203.0.113.5/32"
}

run "v2_two_nodes" {
  command = apply
  assert {
    condition     = toset(keys(output.machines)) == toset(["cp", "worker"]) && alltrue([for n in values(output.machines) : startswith(n.name, "itmo-v2-")])
    error_message = "Нужны две отдельные ВМ v2."
  }
  assert {
    condition     = output.machines.cp.cores == 2 && output.machines.cp.memory == 2 && output.machines.worker.cores == 4 && output.machines.worker.memory == 4
    error_message = "Worker v2 должен получить 4 vCPU и 4 ГиБ."
  }
  assert {
    condition     = output.machines.cp.node_ip == "10.202.0.10" && output.machines.worker.node_ip == "10.202.0.11"
    error_message = "Адреса нод v2 не совпадают с инвентарём."
  }
}
