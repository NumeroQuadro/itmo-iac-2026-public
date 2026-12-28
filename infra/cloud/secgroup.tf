resource "yandex_vpc_security_group" "lab" {
  name       = local.prefix
  network_id = yandex_vpc_network.lab.id

  ingress {
    description    = "SSH from operator only"
    protocol       = "TCP"
    port           = 22
    v4_cidr_blocks = [var.operator_cidr]
  }
  ingress {
    description       = "Kubernetes API, kubelet and Flannel between lab nodes"
    protocol          = "ANY"
    predefined_target = "self_security_group"
  }
  egress {
    description    = "Package and container downloads"
    protocol       = "ANY"
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}
