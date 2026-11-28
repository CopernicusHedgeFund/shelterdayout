<?php
// Server-side traffic push (cron only), so traffic reports work with Ward's laptop off and without
// GitHub runners having to get past the host's bot check.
// Cron (hourly):  php /home/pwycuxm0hcts/public_html/shelterdayout.com/api/traffic_push.php
// First run makes an SSH deploy key in sdo_private/ and publishes ONLY its public half at /api/deploy_key.pub.
// Once that public key is added as a write deploy key on the GitHub repo, each run pushes
// data/traffic_live.json (aggregates only, same as traffic.php) to the traffic-data branch.
if (php_sapi_name() !== 'cli') { http_response_code(404); exit; }
require __DIR__ . '/_lib.php';
require __DIR__ . '/_traffic.php';
$priv = sdo_private();
$key = "$priv/gh_deploy_key";
if (!is_file($key)) {
    exec('ssh-keygen -q -t ed25519 -N "" -C "shelterdayout-server-traffic" -f ' . escapeshellarg($key) . ' 2>&1', $o, $rc);
    if ($rc !== 0) { fwrite(STDERR, "ssh-keygen failed: " . implode("\n", $o) . "\n"); exit(1); }
    chmod($key, 0600);
}
@copy("$key.pub", __DIR__ . '/deploy_key.pub');   // public half only: safe to publish
$work = "$priv/traffic_push";
exec('rm -rf ' . escapeshellarg($work)); @mkdir("$work/data", 0700, true);
file_put_contents("$work/data/traffic_live.json", json_encode(sdo_traffic_summary(), JSON_UNESCAPED_SLASHES));
$ssh = 'ssh -i ' . escapeshellarg($key) . ' -p 443 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=' . escapeshellarg("$priv/gh_known_hosts");
$cmd = 'cd ' . escapeshellarg($work) . ' && git init -q -b traffic-data && git config user.name shelterdayout-server && git config user.email hello@shelterdayout.com'
     . ' && git add data/traffic_live.json && git commit -qm ' . escapeshellarg('Traffic snapshot (server) ' . gmdate('Y-m-d\TH:i\Z'))
     . ' && GIT_SSH_COMMAND=' . escapeshellarg($ssh) . ' git push -q -f git@ssh.github.com:CopernicusHedgeFund/shelterdayout.git traffic-data 2>&1';
exec($cmd, $out, $rc);
file_put_contents("$priv/traffic_push.log", gmdate('c') . " rc=$rc " . implode(' | ', $out) . "\n", FILE_APPEND);
echo $rc === 0 ? "pushed\n" : "push failed: " . implode("\n", $out) . "\n";
exit($rc);
