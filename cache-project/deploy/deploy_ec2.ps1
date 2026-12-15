# Run from PowerShell in the Project folder:   .\cache-project\deploy\deploy_ec2.ps1 -Ip <PUBLIC_IP> -Key <path\to\key.pem>
param([Parameter(Mandatory = $true)][string]$Ip, [Parameter(Mandatory = $true)][string]$Key)
$ErrorActionPreference = "Stop"
$root = Resolve-Path "$PSScriptRoot\..\.."
Write-Host "== uploading code to $Ip"
scp -i $Key -o StrictHostKeyChecking=accept-new "$root\cache-project-deploy.zip" "$PSScriptRoot\remote_start.sh" "ubuntu@${Ip}:~/"
Write-Host "== starting the service on the server"
ssh -i $Key "ubuntu@$Ip" "sed -i 's/\r$//' ~/remote_start.sh && bash ~/remote_start.sh"
Write-Host "== checking from this laptop"
curl.exe -s "http://${Ip}:8000/health"
Write-Host ""
python "$root\cache-project\scripts\demo.py" --url "http://${Ip}:8000" --show-failure
Write-Host "== open http://${Ip}:8000/docs in the browser for the screenshot"
