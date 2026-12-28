#!/usr/bin/perl
# myUplink Bridge – settings & OAuth connect page (LoxBerry htmlauth area).

use strict;
use warnings;
use CGI;
use URI::Escape;
use LoxBerry::System;
use LoxBerry::Web;
use LoxBerry::JSON;

my $cgi   = CGI->new;
my $title = "myUplink Bridge";

my $cfgfile = "$lbpconfigdir/myuplink.json";
my $jsonobj = LoxBerry::JSON->new();
my $cfg     = $jsonobj->open(filename => $cfgfile);

$cfg->{Main} //= {};
$cfg->{Mqtt} //= {};

# Default redirect URI – points back at this plugin's callback CGI.
my $host            = $ENV{HTTP_HOST} || "loxberry";
my $default_redirect = "http://$host/admin/plugins/myuplink/oauth_callback.cgi";
$cfg->{Main}{redirecturi} ||= $default_redirect;

# ---- Save settings -------------------------------------------------------
my $saved = 0;
my $action = $cgi->param('action') // '';

if ($action eq 'save') {
    $cfg->{Main}{clientid}     = $cgi->param('clientid')     // '';
    $cfg->{Main}{clientsecret} = $cgi->param('clientsecret') // '';
    $cfg->{Main}{redirecturi}  = $cgi->param('redirecturi')  || $default_redirect;
    my $pi = int($cgi->param('pollinterval') // 60);
    $cfg->{Main}{pollinterval} = ($pi >= 10) ? $pi : 60;
    my $pfx = $cgi->param('topicprefix') || 'myuplink';
    $pfx =~ s/[#+ \t\/]/_/g;   # strip MQTT wildcard/separator chars
    $pfx = 'myuplink' unless length($pfx);
    $cfg->{Main}{topicprefix}  = $pfx;
    $cfg->{Main}{writeenabled} = $cgi->param('writeenabled') ? \1 : \0;

    $cfg->{Mqtt}{usegatewaycreds} = $cgi->param('usegatewaycreds') ? \1 : \0;
    $cfg->{Mqtt}{brokerhost}      = $cgi->param('brokerhost') // '';
    $cfg->{Mqtt}{brokerport}      = int($cgi->param('brokerport') // 1883) || 1883;
    $cfg->{Mqtt}{brokeruser}      = $cgi->param('brokeruser') // '';
    $cfg->{Mqtt}{brokerpass}      = $cgi->param('brokerpass') // '';

    $jsonobj->write();
    $saved = 1;
}

# ---- Save parameter filter -----------------------------------------------
my $filter_saved = 0;
if ($action eq 'save_filter') {
    # All checked boxes arrive as "param_<deviceId>_<paramId>" values.
    # We invert: anything NOT checked goes into excludedparams.
    my $cache_file = "$lbpdatadir/points_cache.json";
    my @excluded;
    if (-f $cache_file) {
        local $/;
        open(my $cf, '<', $cache_file) or die;
        my $raw = <$cf>;
        close($cf);
        eval {
            require JSON;
            my $cache = JSON::decode_json($raw);
            for my $dev (@{ $cache->{devices} // [] }) {
                my $dev_id = $dev->{id};
                for my $param (@{ $dev->{params} // [] }) {
                    my $pid     = $param->{id};
                    my $box_key = "param_${dev_id}_${pid}";
                    # Checkbox is absent from POST when unchecked.
                    unless (defined $cgi->param($box_key)) {
                        push @excluded, "$dev_id/$pid";
                    }
                }
            }
        };
    }
    $cfg->{Main}{excludedparams} = \@excluded;
    $jsonobj->write();
    $filter_saved = 1;
}

# ---- Authorization state -------------------------------------------------
my $tokens     = {};
my $tokensfile = "$lbpconfigdir/tokens.json";
if (open(my $tf, '<', $tokensfile)) {
    local $/;
    my $raw = <$tf>;
    close($tf);
    eval { require JSON; $tokens = JSON::decode_json($raw); };
}
my $authorized = ($tokens->{refresh_token}) ? 1 : 0;

# Generate a one-use state nonce for CSRF protection. Written to a temp file;
# oauth_callback.cgi reads, validates, and deletes it.
my $state      = sprintf("%x%x%x", time(), $$, int(rand(0xFFFFFF)));
my $state_file = "$lbpconfigdir/oauth_state.tmp";
if (open(my $sf, '>', $state_file)) {
    print $sf $state;
    close($sf);
    chmod 0600, $state_file;
}

my $scope         = uri_escape("READSYSTEM WRITESYSTEM offline_access");
my $authorize_url =
    "https://api.myuplink.com/oauth/authorize"
    . "?response_type=code"
    . "&client_id="    . uri_escape($cfg->{Main}{clientid} // '')
    . "&redirect_uri=" . uri_escape($cfg->{Main}{redirecturi})
    . "&scope=$scope"
    . "&state="        . uri_escape($state);

# ---- Load points cache ---------------------------------------------------
my $cache        = undef;
my $cache_file   = "$lbpdatadir/points_cache.json";
if (-f $cache_file) {
    local $/;
    open(my $cf, '<', $cache_file) or die;
    my $raw = <$cf>;
    close($cf);
    eval { require JSON; $cache = JSON::decode_json($raw); };
}

my $excluded_set = {};
for my $key (@{ $cfg->{Main}{excludedparams} // [] }) {
    $excluded_set->{$key} = 1;
}

# ---- Render --------------------------------------------------------------
LoxBerry::Web::lbheader($title, "https://wiki.loxberry.de/", "");

my $checked_write = $cfg->{Main}{writeenabled} ? 'checked' : '';
my $checked_gw    = (!defined $cfg->{Mqtt}{usegatewaycreds} || $cfg->{Mqtt}{usegatewaycreds}) ? 'checked' : '';

print <<"HTML";
<style>
.tab-bar { display:flex; gap:4px; margin-bottom:16px; border-bottom:2px solid #ccc; padding-bottom:0; }
.tab-btn { padding:8px 18px; border:1px solid #ccc; border-bottom:none; border-radius:4px 4px 0 0;
           background:#f0f0f0; cursor:pointer; font-size:14px; }
.tab-btn.active { background:#fff; border-bottom:2px solid #fff; margin-bottom:-2px; font-weight:bold; }
.tab-pane { display:none; }
.tab-pane.active { display:block; }
.device-block { border:1px solid #ddd; border-radius:6px; padding:12px 16px; margin-bottom:16px; background:#fafafa; }
.device-block h3 { margin:0 0 4px; font-size:15px; }
.device-meta { color:#666; font-size:12px; margin-bottom:10px; }
.param-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:4px 12px; }
.param-row { display:flex; align-items:center; gap:6px; font-size:13px; }
.param-row label { cursor:pointer; flex:1; }
.unit { color:#888; font-size:11px; }
.writable-badge { font-size:10px; color:#fff; background:#2a7d2e; border-radius:3px; padding:1px 4px; }
.filter-actions { display:flex; gap:8px; margin-bottom:12px; }
.filter-actions button { font-size:12px; padding:3px 10px; }
.cache-info { color:#888; font-size:12px; margin-top:4px; }
</style>

<div class="content">
<div class="tab-bar">
  <button class="tab-btn active" onclick="showTab('settings',this)">Settings</button>
  <button class="tab-btn" onclick="showTab('filter',this)">Parameter filter</button>
</div>

<!-- ===== SETTINGS TAB ===== -->
<div id="tab-settings" class="tab-pane active">
HTML

print "<p style='color:green'><b>Settings saved.</b></p>" if $saved;
print "<p style='color:green'><b>Parameter filter saved.</b></p>" if $filter_saved;

print <<"HTML";
<h2>myUplink account</h2>
<p>Create an application at <a href="https://dev.myuplink.com" target="_blank">dev.myuplink.com</a>
and register the <strong>Callback URL</strong> shown below in the developer portal.</p>
<pre style="background:#f5f5f5;padding:8px;border-radius:4px">$cfg->{Main}{redirecturi}</pre>

<form method="post" action="index.cgi">
<input type="hidden" name="action" value="save">
<table>
  <tr><td><b>Client ID</b></td>
      <td><input name="clientid" size="50" value="@{[ $cgi->escapeHTML($cfg->{Main}{clientid} // '') ]}"></td></tr>
  <tr><td><b>Client Secret</b></td>
      <td><input name="clientsecret" type="password" size="50"
           value="@{[ $cgi->escapeHTML($cfg->{Main}{clientsecret} // '') ]}"></td></tr>
  <tr><td><b>Callback / Redirect URI</b></td>
      <td><input name="redirecturi" size="60"
           value="@{[ $cgi->escapeHTML($cfg->{Main}{redirecturi}) ]}"></td></tr>
  <tr><td><b>Poll interval (s)</b></td>
      <td><input name="pollinterval" size="6"
           value="@{[ $cfg->{Main}{pollinterval} // 60 ]}"></td></tr>
  <tr><td><b>MQTT topic prefix</b></td>
      <td><input name="topicprefix" size="20"
           value="@{[ $cgi->escapeHTML($cfg->{Main}{topicprefix} // 'myuplink') ]}"></td></tr>
  <tr><td><b>Allow writes from Loxone</b></td>
      <td><input type="checkbox" name="writeenabled" id="writeenabled" $checked_write>
          <label for="writeenabled">Enable</label></td></tr>
</table>

<h2>MQTT broker</h2>
<table>
  <tr><td><b>Use LoxBerry MQTT Gateway credentials</b></td>
      <td><input type="checkbox" name="usegatewaycreds" id="usegatewaycreds" $checked_gw>
          <label for="usegatewaycreds">Enable</label></td></tr>
  <tr><td><b>Broker host (override)</b></td>
      <td><input name="brokerhost" size="30"
           value="@{[ $cgi->escapeHTML($cfg->{Mqtt}{brokerhost} // '') ]}"></td></tr>
  <tr><td><b>Broker port</b></td>
      <td><input name="brokerport" size="6"
           value="@{[ $cfg->{Mqtt}{brokerport} // 1883 ]}"></td></tr>
  <tr><td><b>Broker user</b></td>
      <td><input name="brokeruser" size="20"
           value="@{[ $cgi->escapeHTML($cfg->{Mqtt}{brokeruser} // '') ]}"></td></tr>
  <tr><td><b>Broker pass</b></td>
      <td><input name="brokerpass" type="password" size="20"
           value="@{[ $cgi->escapeHTML($cfg->{Mqtt}{brokerpass} // '') ]}"></td></tr>
</table>
<p><button type="submit">Save settings</button></p>
</form>

<h2>Connection</h2>
HTML

if ($authorized) {
    print "<p style='color:green'><b>&#10003; Authorized.</b> The bridge has a valid refresh token.</p>\n";
    print "<p><a href='$authorize_url'><button type='button'>Re-authorize</button></a></p>\n";
} else {
    print "<p style='color:#b00'><b>&#10007; Not authorized yet.</b> "
        . "Save your Client ID / Secret first, then click Connect.</p>\n";
    print "<p><a href='$authorize_url'><button type='button'>Connect to myUplink</button></a></p>\n";
}

print "</div>\n";  # end tab-settings

# ===== FILTER TAB =====
print "<div id=\"tab-filter\" class=\"tab-pane\">\n";
print "<h2>Parameter filter</h2>\n";
print "<p>Check the parameters you want published to MQTT. Unchecked parameters are silently skipped by the daemon.</p>\n";

if (!$cache || !@{ $cache->{devices} // [] }) {
    print "<p style='color:#888'><em>No parameters cached yet &mdash; the daemon writes this list after its first successful poll. "
        . "If you just installed the plugin, wait one poll interval and reload this page.</em></p>\n";
} else {
    my $updated = $cgi->escapeHTML($cache->{updated} // '');
    print "<p class='cache-info'>Last updated: $updated</p>\n";
    print "<form method='post' action='index.cgi'>\n";
    print "<input type='hidden' name='action' value='save_filter'>\n";

    for my $dev (@{ $cache->{devices} }) {
        my $dev_id      = $cgi->escapeHTML($dev->{id}      // '');
        my $dev_name    = $cgi->escapeHTML($dev->{name}    // $dev->{id});
        my $system_name = $cgi->escapeHTML($dev->{system}  // '');
        my @params      = @{ $dev->{params} // [] };
        my $count       = scalar @params;
        print "<div class='device-block'>\n";
        print "<h3>$dev_name</h3>\n";
        print "<div class='device-meta'>$system_name &mdash; $count parameters &mdash; ID: $dev_id</div>\n";

        print "<div class='filter-actions'>\n";
        print "<button type='button' onclick='selectAll(this,true)'>Select all</button>\n";
        print "<button type='button' onclick='selectAll(this,false)'>Select none</button>\n";
        print "</div>\n";

        print "<div class='param-grid'>\n";
        for my $param (@params) {
            my $pid      = $param->{id}       // '';
            my $pname    = $cgi->escapeHTML($param->{name} // $pid);
            my $unit     = $cgi->escapeHTML($param->{unit} // '');
            my $writable = $param->{writable} ? 1 : 0;
            my $box_key  = "param_${dev_id}_${pid}";
            my $ex_key   = "$dev->{id}/$pid";
            my $checked  = $excluded_set->{$ex_key} ? '' : 'checked';
            my $badge    = $writable ? "<span class='writable-badge'>W</span>" : '';
            my $unit_span = $unit ? "<span class='unit'>($unit)</span>" : '';

            print "<div class='param-row'>\n";
            print "<input type='checkbox' name='$box_key' id='$box_key' $checked>\n";
            print "<label for='$box_key'>$pname $unit_span $badge</label>\n";
            print "</div>\n";
        }
        print "</div>\n";  # param-grid
        print "</div>\n";  # device-block
    }

    print "<p><button type='submit'>Save filter</button></p>\n";
    print "</form>\n";
}

print "</div>\n";  # end tab-filter

print <<"HTML";
</div> <!-- .content -->

<script>
function showTab(name, btn) {
    document.querySelectorAll('.tab-pane').forEach(function(p){ p.classList.remove('active'); });
    document.querySelectorAll('.tab-btn').forEach(function(b){ b.classList.remove('active'); });
    document.getElementById('tab-' + name).classList.add('active');
    btn.classList.add('active');
}
function selectAll(btn, checked) {
    var \$boxes = \$(btn).parent().next().find('input[type=checkbox]');
    \$boxes.prop('checked', checked);
    \$boxes.each(function() { try { \$(this).checkboxradio('refresh'); } catch(e) {} });
}
</script>
HTML

LoxBerry::Web::lbfooter();
exit 0;
