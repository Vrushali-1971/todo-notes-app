variable "aws_region" {
  type        = string
  description = "AWS region where the EKS infrastructure will be deployed"
  default     = "us-west-2"
}

variable "cluster_name" {
  type        = string
  description = "Name of the Amazon EKS cluster"
  default     = "todo-notes-cluster"
}

variable "vpc_cidr" {
  type        = string
  description = "IPv4 CIDR block for the VPC"
  default     = "10.0.0.0/16"
}

variable "node_instance_type" {
  type        = string
  description = "EC2 instance type for the EKS managed worker nodes"
  default     = "t3.medium"
}

variable "cluster_version" {
  type        = string
  description = "Kubernetes version for the Amazon EKS cluster"
  default     = "1.35"
}

variable "node_desired_count" {
  type        = number
  description = "Desired number of worker nodes in the EKS managed node group"
  default     = 2
}

variable "node_min_count" {
  type        = number
  description = "Minimum number of worker nodes in the EKS managed node group"
  default     = 1
}

variable "node_max_count" {
  type        = number
  description = "Maximum number of worker nodes in the EKS managed node group"
  default     = 2
}
