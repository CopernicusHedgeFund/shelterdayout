<?php
// Contact and corrections form. Sends one plain email to the site's mailbox; nothing is stored except a daily
// count per sender (a salted hash, never the address) so the form cannot be used to flood the mailbox.
@ini_set('display_errors', '0');
require __DIR__ . '/_lib.php';
header('X-Robots-Tag: noindex'); header('Cache-Control: no-store');
function back($q) { header('Location: /contact/?' . $q . '#form', true, 303); exit; }
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') back('sent=0');
if (trim((string)($_POST['website'] ?? '')) !== '') back('sent=1');            // honeypot: pretend it worked
$clean = fn($v, $n) => mb_substr(trim(preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F]/u', '', (string)$v)), 0, $n);
$one = fn($v, $n) => preg_replace('/[\r\n]+/', ' ', $clean($v, $n));
$kind = in_array($_POST['kind'] ?? '', ['fix', 'add', 'remove', 'other'], true) ? $_POST['kind'] : 'other';
$from = $one($_POST['email'] ?? '', 200); $rescue = $one($_POST['rescue'] ?? '', 200); $page = $one($_POST['page'] ?? '', 300);
$msg = $clean($_POST['message'] ?? '', 4000);
if (!filter_var($from, FILTER_VALIDATE_EMAIL) || mb_strlen($msg) < 10) back('sent=0');
if (preg_match_all('#https?://#i', $msg) > 3) back('sent=0');
$dir = sdo_private() . '/contact'; @mkdir($dir, 0700, true);
$f = $dir . '/' . gmdate('Y-m-d') . '.json'; $n = json_decode((string)@file_get_contents($f), true) ?: [];
$k = substr(hash('sha256', sdo_secret() . '|' . ($_SERVER['REMOTE_ADDR'] ?? '')), 0, 16);
if (($n[$k] ?? 0) >= 5 || array_sum($n) >= 200) back('sent=0');
$n[$k] = ($n[$k] ?? 0) + 1; @file_put_contents($f, json_encode($n), LOCK_EX);
foreach (glob($dir . '/*.json') ?: [] as $old) if (filemtime($old) < time() - 3 * 86400) @unlink($old);
$labels = ['fix' => 'Fix a listing', 'add' => 'Add a rescue', 'remove' => 'Remove a listing', 'other' => 'Other'];
$body = "Form: {$labels[$kind]}\nRescue: $rescue\nPage: $page\nReply to: $from\n\n$msg\n\n-- sent from the PetRescueNearMe contact form";
$ok = @mail('hello@petrescuenearme.com', '[PetRescueNearMe] ' . $labels[$kind] . ($rescue !== '' ? ': ' . $rescue : ''), $body,
            "From: PetRescueNearMe form <forms@petrescuenearme.com>\r\nReply-To: $from\r\nContent-Type: text/plain; charset=UTF-8", '-fforms@petrescuenearme.com');
back($ok ? 'sent=1' : 'sent=0');
