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

# ---- Save ----------------------------------------------------------------
my $saved = 0;
if (($cgi->param('action') // '') eq 'save') {
    $cfg->{Main}{clientid}     = $cgi->param('clientid')     // '';
    $cfg->{Main}{clientsecret} = $cgi->param('clientsecret') // '';
    $cfg->{Main}{redirecturi}  = $cgi->param('redirecturi')  || $default_redirect;
    $cfg->{Main}{pollinterval} = int($cgi->param('pollinterval') // 60) || 60;
    $cfg->{Main}{topicprefix}  = $cgi->param('topicprefix')  || 'myuplink';
    $cfg->{Main}{writeenabled} = $cgi->param('writeenabled') ? \1 : \0;

    $cfg->{Mqtt}{usegatewaycreds} = $cgi->param('usegatewaycreds') ? \1 : \0;
    $cfg->{Mqtt}{brokerhost}      = $cgi->param('brokerhost') // '';
    $cfg->{Mqtt}{brokerport}      = int($cgi->param('brokerport') // 1883) || 1883;
    $cfg->{Mqtt}{brokeruser}      = $cgi->param('brokeruser') // '';
    $cfg->{Mqtt}{brokerpass}      = $cgi->param('brokerpass') // '';

    $jsonobj->write();
    $saved = 1;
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

my $scope         = uri_escape("READSYSTEM WRITESYSTEM offline_access");
my $authorize_url =
    "https://api.myuplink.com/oauth/authorize"
    . "?response_type=code"
    . "&client_id="    . uri_escape($cfg->{Main}{clientid} // '')
    . "&redirect_uri=" . uri_escape($cfg->{Main}{redirecturi})
    . "&scope=$scope"
    . "&state=loxberry";

# ---- Render --------------------------------------------------------------
LoxBerry::Web::lbheader($title, "https://wiki.loxberry.de/", "");

my $checked_write = $cfg->{Main}{writeenabled} ? 'checked' : '';
my $checked_gw    = (!defined $cfg->{Mqtt}{usegatewaycreds} || $cfg->{Mqtt}{usegatewaycreds}) ? 'checked' : '';

print <<"HTML";
<div class="content">
HTML

print "<p style='color:green'><b>Settings saved.</b></p>" if $saved;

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
      <td><input type="checkbox" name="writeenabled" $checked_write></td></tr>
</table>

<h2>MQTT broker</h2>
<table>
  <tr><td><b>Use LoxBerry MQTT Gateway credentials</b></td>
      <td><input type="checkbox" name="usegatewaycreds" $checked_gw></td></tr>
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

print "</div>\n";
LoxBerry::Web::lbfooter();
exit 0;
