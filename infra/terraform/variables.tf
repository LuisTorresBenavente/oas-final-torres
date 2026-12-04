variable "aws_region" {
  description = "AWS region for all CanchaYa resources."
  type        = string
  default     = "us-east-1"

  validation {
    condition     = var.aws_region == "us-east-1"
    error_message = "The CanchaYa deployment is pinned to us-east-1."
  }
}

variable "project_name" {
  description = "Prefix for resource names."
  type        = string
  default     = "canchaya"
}

variable "alert_email" {
  description = "Email address that must confirm the SNS alarm subscription."
  type        = string

  validation {
    condition     = can(regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", var.alert_email))
    error_message = "alert_email must be a valid email address."
  }
}

variable "github_repository" {
  description = "GitHub repository allowed to assume the deployment role, in owner/repository form."
  type        = string

  validation {
    condition     = can(regex("^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", var.github_repository))
    error_message = "github_repository must use owner/repository form."
  }
}

variable "alb_origin_domain" {
  description = "DNS name created by the Kubernetes AWS Load Balancer Controller. Set after applying the Ingress."
  type        = string
  default     = ""
}

variable "alb_arn_suffix" {
  description = "ARN suffix of the Ingress ALB, e.g. app/canchaya-public-alb/0123456789abcdef."
  type        = string
  default     = ""
}

variable "db_username" {
  description = "Administrator username for the private RDS PostgreSQL database."
  type        = string
  default     = "canchaya_admin"

  validation {
    condition     = can(regex("^[A-Za-z][A-Za-z0-9_]{0,62}$", var.db_username))
    error_message = "db_username must start with a letter and contain only letters, digits, or underscores."
  }
}
