variable "environment" {
  type    = string
  default = "dev"
  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "The environment is dev or prod."
  }
}

variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "aws_profile" {
  description = "Empty in CI, where the credentials come from the environment."
  type        = string
  default     = "agentic"
}

variable "daily_usd" {
  description = "Model spend for all visitors, per UTC day. The service refuses a study past it."
  type        = number
  default     = 0.20
  validation {
    condition     = var.daily_usd <= 0.20
    error_message = "The agreed cap is $0.20 a day."
  }
}

variable "sign_in" {
  description = "False switches sign-in off and leaves only the public demo. Accounts and kept studies stay."
  type        = bool
  default     = true
}

variable "teams" {
  description = "One group, and one private space of kept studies, for each. Two examples."
  type        = set(string)
  default     = ["north", "south"]
  validation {
    condition     = alltrue([for name in var.teams : can(regex("^[a-z0-9][a-z0-9-]{0,31}$", name))])
    error_message = "A team name has 1 to 32 small letters, digits or dashes."
  }
}

variable "models" {
  description = "The only models the service may call."
  type        = set(string)
  default     = ["google.gemma-3-12b-it", "deepseek.v3.2"]
}

variable "track_record_host" {
  description = "The public site whose daily track-record file the page reads."
  type        = string
  default     = "d5m79jfuo76r4.cloudfront.net"
}

variable "adapter_layer" {
  description = "AWS Lambda Web Adapter 0.9.1 for arm64: runs the web server inside Lambda."
  type        = string
  default     = "arn:aws:lambda:ap-south-1:753240598075:layer:LambdaAdapterLayerArm64:25"
}
