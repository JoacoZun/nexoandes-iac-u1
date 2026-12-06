# Learner Lab: un SCP deniega s3:GetBucketObjectLockConfiguration, lectura obligatoria del
# recurso aws_s3_bucket (intento run 47688495015, 2026-12-06). El bucket lo crea el pipeline
# tras la aprobación (deployment.py ensure_coordination_bucket); Terraform declara y verifica
# bloqueo público, propiedad, cifrado y política. Sin force_destroy: limpieza explícita.
locals {
  coordination_bucket_arn = "arn:aws:s3:::${var.coordination_bucket}"
}
resource "aws_s3_bucket_public_access_block" "coordination" {
  bucket                  = var.coordination_bucket
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
  lifecycle {
    precondition {
      condition     = var.coordination_bucket != var.state_bucket_name
      error_message = "No usar el bucket backend para coordinación."
    }
  }
}
resource "aws_s3_bucket_ownership_controls" "coordination" {
  bucket = var.coordination_bucket
  rule { object_ownership = "BucketOwnerEnforced" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "coordination" {
  bucket = var.coordination_bucket
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
resource "aws_s3_bucket_policy" "coordination" {
  bucket = var.coordination_bucket
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport", Effect = "Deny", Principal = "*", Action = "s3:*",
      Resource  = [local.coordination_bucket_arn, "${local.coordination_bucket_arn}/*"],
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.coordination]
}
