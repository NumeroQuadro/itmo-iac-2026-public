output "machines" {
  value = {
    for name, vm in yandex_compute_instance.node : name => {
      name         = vm.hostname
      cores        = vm.resources[0].cores
      memory       = vm.resources[0].memory
      ansible_host = vm.network_interface[0].nat_ip_address
      node_ip      = vm.network_interface[0].ip_address
    }
  }
}
