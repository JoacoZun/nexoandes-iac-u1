# Cada run evalúa expresiones puras: no hay providers, recursos, data ni backend.
# Estos números son fixtures sintéticos, NO un plan docente aprobado.
variables {
  build_ref   = "synthetic-offline"
  app_version = "v1"
  portal_settings = {
    account_id          = "000000000000"
    aws_region          = "us-east-1"
    asg_name            = "synthetic-na-u3-c50-a008-asg"
    target_group_arn    = "arn:aws:elasticloadbalancing:us-east-1:000000000000:targetgroup/synthetic/0000000000000000"
    coord_bucket        = "synthetic-na-u3-c50-a008-control"
    coord_prefix        = "na-u3-c50-a008/control"
    replacement_reserve = 2
    max_load_seconds    = 60
    max_cpu_percent     = 30
    max_workers         = 1
  }
}

run "identity_and_separate_state" {
  command = plan
  assert {
    condition     = output.identity.x == 8 && output.identity.student == "a008" && output.identity.course == "c50" && output.contexts.aws.future_state_key == "u3/c50/a008/aws/terraform.tfstate"
    error_message = "Conservar identidad y key U3 independiente."
  }
  assert {
    condition     = !output.readiness.cloud_enabled && !output.contexts.azure.changed && output.contexts.azure.phase == "U2" && output.contexts.azure.version == "v1"
    error_message = "No habilitar cloud ni cambiar Azure heredado."
  }
}

run "render_and_compress" {
  command = plan
  assert {
    condition     = output.bootstrap.compressed_bytes > 0 && output.bootstrap.compressed_bytes < 16384 && output.bootstrap.encoding == "base64gzip_once" && output.bootstrap.template_sha256 == "afff06ef9956693922e8b3ea052be8a99bb3b6cdc8dbcde83f90b1259bf4b1e6"
    error_message = "Comprobar plantilla intacta y payload gzip completo menor de 16 KiB."
  }
  assert {
    condition     = output.portal_config.instance_limit == 6 && output.portal_config.build == "synthetic-offline" && output.bootstrap.execution == "not_executed"
    error_message = "El renderizado es local y sin secretos ni ejecución."
  }
}

run "et_package_shell_wrapper_and_compress" {
  command = plan
  variables {
    portal_package = "et"
    app_version    = "et"
  }
  assert {
    condition     = output.bootstrap.package == "et" && output.bootstrap.package_version == "1.0.0" && output.bootstrap.template_sha256 == "b3582fa67759a7b1d5a751e62f562d39d402a3bc8790bffe69b8cb9938574e84" && output.bootstrap.format == "shell_wrapper" && output.bootstrap.rendered_embedded
    error_message = "ET usa la plantilla docente intacta dentro del envoltorio de script único (INC-ET-002)."
  }
  assert {
    condition     = output.bootstrap.compressed_bytes > 0 && output.bootstrap.compressed_bytes < 16384 && output.portal_config.app_version == "et"
    error_message = "El user data ET comprimido debe quedar bajo 16 KiB."
  }
}

run "technical_maxima_are_not_authorization" {
  command = plan
  variables {
    build_ref = "synthetic-offline-with-longer-build-reference-0123456789"
    portal_settings = {
      account_id          = "000000000000"
      aws_region          = "us-west-2"
      asg_name            = "synthetic-na-u3-c50-a008-asg"
      target_group_arn    = "arn:aws:elasticloadbalancing:us-west-2:000000000000:targetgroup/synthetic/0000000000000000"
      coord_bucket        = "synthetic-na-u3-c50-a008-control"
      coord_prefix        = "na-u3-c50-a008/control"
      replacement_reserve = 3
      max_load_seconds    = 300
      max_cpu_percent     = 70
      max_workers         = 2
    }
  }
  assert {
    condition     = output.bootstrap.compressed_bytes < 16384 && !output.readiness.teacher_trial_plan_approved
    error_message = "Los máximos técnicos deben renderizar sin autorizar ensayos."
  }
}

run "invalid_x_rejected" {
  command = plan
  variables { x = 0 }
  expect_failures = [var.x]
}

run "invalid_course_rejected" {
  command = plan
  variables { course = "section50" }
  expect_failures = [var.course]
}

run "token_like_build_rejected" {
  command = plan
  variables { build_ref = "must not contain spaces or secrets" }
  expect_failures = [var.build_ref]
}

run "invalid_settings_rejected" {
  command = plan
  variables {
    portal_settings = {
      account_id          = "000000000000"
      aws_region          = "us-east-1"
      asg_name            = "synthetic-na-u3-c50-a008-asg"
      target_group_arn    = "arn:aws:elasticloadbalancing:us-west-2:000000000000:targetgroup/synthetic/0000000000000000"
      coord_bucket        = "synthetic-na-u3-c50-a008-control"
      coord_prefix        = "na-u3-c50-a008/control"
      replacement_reserve = 2
      max_load_seconds    = 301
      max_cpu_percent     = 71
      max_workers         = 3
    }
  }
  expect_failures = [var.portal_settings]
}

run "invalid_version_rejected" {
  command = plan
  variables { app_version = "" }
  expect_failures = [var.app_version]
}
