#!/usr/bin/env bash
# Preflight U3 de SOLO LECTURA para Git Bash. No crea, modifica ni elimina recursos.
# Uso: bash u3/scripts/preflight_readonly.sh [perfil] [región]
# Resultado: u3/local/preflight/<UTC>/ (ignorado por Git; contiene ID de cuenta: no publicar sin sanear).
set -u
PROFILE="${1:-nexoandes-u2}"
REGION="${2:-us-east-1}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="$ROOT/u3/local/preflight/$STAMP"
mkdir -p "$OUT"
export AWS_PAGER=""
STATUS="$OUT/status.tsv"
printf 'utc\tcheck\texit_code\n' > "$STATUS"

run() { # run <nombre> <comando aws ...>  (solo describe/get/list)
  local name="$1"; shift
  "$@" --profile "$PROFILE" --output json > "$OUT/$name.json" 2> "$OUT/$name.err"
  local rc=$?
  printf '%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$name" "$rc" >> "$STATUS"
  if [ "$rc" -eq 0 ]; then echo "OK    $name"; else echo "FALLO $name (ver $name.err)"; fi
}

echo "Preflight U3 solo lectura -> $OUT"
run identity        aws sts get-caller-identity --region "$REGION"
for R in us-east-1 us-west-2; do
  run "ec2-$R"      aws ec2 describe-instances --region "$R" --filters Name=instance-state-name,Values=pending,running,stopping,stopped,shutting-down \
                      --query 'Reservations[].Instances[].{id:InstanceId,state:State.Name,type:InstanceType,name:Tags[?Key==`Name`]|[0].Value}'
  run "asg-$R"      aws autoscaling describe-auto-scaling-groups --region "$R" \
                      --query 'AutoScalingGroups[].{name:AutoScalingGroupName,desired:DesiredCapacity,min:MinSize,max:MaxSize}'
done
run instance-profile aws iam get-instance-profile --instance-profile-name LabInstanceProfile --region "$REGION"
run slr-autoscaling  aws iam get-role --role-name AWSServiceRoleForAutoScaling --region "$REGION" --query 'Role.Arn'
run slr-elb          aws iam get-role --role-name AWSServiceRoleForElasticLoadBalancing --region "$REGION" --query 'Role.Arn'
run ami-ubuntu2404   aws ssm get-parameter --region "$REGION" --name /aws/service/canonical/ubuntu/server/24.04/stable/current/amd64/hvm/ebs-gp3/ami-id --query 'Parameter.Value'
AMI="$(tr -d '"\r\n ' < "$OUT/ami-ubuntu2404.json" 2>/dev/null)"
if [ -n "$AMI" ]; then
  run ami-detail     aws ec2 describe-images --region "$REGION" --image-ids "$AMI" \
                       --query 'Images[0].{id:ImageId,name:Name,arch:Architecture,root:RootDeviceName,size:BlockDeviceMappings[0].Ebs.VolumeSize,state:State}'
fi
run az               aws ec2 describe-availability-zones --region "$REGION" --query 'AvailabilityZones[?State==`available`].ZoneName'
run t3-credits       aws ec2 get-default-credit-specification --region "$REGION" --instance-family t3
run t3micro          aws ec2 describe-instance-types --region "$REGION" --instance-types t3.micro --query 'InstanceTypes[0].{vcpu:VCpuInfo.DefaultVCpus,mem:MemoryInfo.SizeInMiB,arch:ProcessorInfo.SupportedArchitectures}'
run vcpu-quota       aws service-quotas get-service-quota --region "$REGION" --service-code ec2 --quota-code L-1216C47A --query 'Quota.Value'
run buckets          aws s3api list-buckets --region "$REGION" --query 'Buckets[].Name'
run u3-vpcs          aws ec2 describe-vpcs --region "$REGION" --filters Name=tag:fase,Values=U3 --query 'Vpcs[].VpcId'
run u3-alarms        aws cloudwatch describe-alarms --region "$REGION" --alarm-name-prefix na-u3- --query 'MetricAlarms[].AlarmName'

# IP pública del operador para allowed_http_cidrs (/32). Servicio de AWS, solo lectura.
curl -s --max-time 10 https://checkip.amazonaws.com > "$OUT/operator-ip.txt" 2>/dev/null && echo "OK    operator-ip" || echo "FALLO operator-ip"

echo
echo "Resumen (exit_code distinto de 0 = consulta fallida o denegada; NO intentar otra API):"
column -t -s $'\t' "$STATUS" 2>/dev/null || cat "$STATUS"
echo
echo "Comparte conmigo: status.tsv y los .json SIN el ID de cuenta (o pega solo los conteos/valores)."
