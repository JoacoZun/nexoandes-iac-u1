resource "aws_s3_bucket" "coordination" {
  bucket        = var.coordination_bucket
  force_destroy = false # operator/control/events requieren limpieza explícita autorizada.
  tags          = merge(local.contract.tags, { Name = "${local.name}-coordination", purpose = "trial-control-not-tfstate" })
  lifecycle {
    precondition {
      condition     = var.coordination_bucket != var.state_bucket_name
      error_message = "No usar el bucket backend para coordinación."
    }
  }
}
resource "aws_s3_bucket_public_access_block" "coordination" {
  bucket                  = aws_s3_bucket.coordination.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_ownership_controls" "coordination" {
  bucket = aws_s3_bucket.coordination.id
  rule { object_ownership = "BucketOwnerEnforced" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "coordination" {
  bucket = aws_s3_bucket.coordination.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}
resource "aws_s3_bucket_policy" "coordination" {
  bucket = aws_s3_bucket.coordination.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyInsecureTransport", Effect = "Deny", Principal = "*", Action = "s3:*",
      Resource  = [aws_s3_bucket.coordination.arn, "${aws_s3_bucket.coordination.arn}/*"],
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.coordination]
}
