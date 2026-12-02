variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "eu-central-1"
}

variable "project" {
  description = "Name prefix for every resource."
  type        = string
  default     = "lunchline"
}

variable "environment" {
  description = "Environment name, used in tags and names (demo, staging, prod)."
  type        = string
  default     = "demo"
}

variable "vpc_cidr" {
  description = "Address range of the VPC; one /24 per availability zone is carved out of it."
  type        = string
  default     = "10.20.0.0/16"
}

variable "az_count" {
  description = "How many availability zones to spread the app over. Two is the minimum for HA."
  type        = number
  default     = 2

  validation {
    condition     = var.az_count >= 2
    error_message = "High availability needs at least two availability zones."
  }
}

variable "image" {
  description = "Container image built by CI, e.g. ghcr.io/socialmediauser1/lunchline:sha-abc1234."
  type        = string
}

variable "instance_type" {
  description = "EC2 type for app and database instances."
  type        = string
  default     = "t3.micro"
}

variable "app_min_size" {
  description = "Never fewer app instances than this (one per AZ)."
  type        = number
  default     = 2
}

variable "app_desired_size" {
  description = "Normal number of app instances."
  type        = number
  default     = 2
}

variable "app_max_size" {
  description = "Upper bound, leaves room for a rolling instance refresh."
  type        = number
  default     = 3
}

variable "menu_items" {
  description = "Comma-separated menu passed to the app as MENU_ITEMS."
  type        = string
  default     = "borscht,varenyky,chicken-kyiv,greek-salad"
}

variable "pickup_slots" {
  description = "Comma-separated pickup times passed to the app as PICKUP_SLOTS."
  type        = string
  default     = "12:00,12:15,12:30,12:45,13:00,13:15,13:30"
}

variable "slot_capacity" {
  description = "Meals the kitchen can prepare per pickup slot per day (SLOT_CAPACITY)."
  type        = number
  default     = 40
}

variable "admin_cidrs" {
  description = "CIDRs allowed to SSH to instances (e.g. [\"203.0.113.7/32\"]). Empty = no SSH at all."
  type        = list(string)
  default     = []
}

variable "ssh_key_name" {
  description = "Existing EC2 key pair name for SSH; null = no key."
  type        = string
  default     = null
}
