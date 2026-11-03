{
  if ($6 ~ /^[0-9]+$/ && $NF ~ /\"/) {
    ip=$1; sub(":.*","",ip);
    sub(/\.[0-9]+\]/,"]",$2);

    reqstart=0;
    for (j=13;j<=NF;j++) {
      if ($j ~ /^\"/) { reqstart=j; break }
    }
    if (reqstart==0) next;

    hb="";
    for (j=13;j<reqstart;j++) hb=hb (j==13?"":" ") $j;

    ua="-"; ref="-";
    if (match(hb, /\{[^}]*\}/)) {
      blk=substr(hb, RSTART+1, RLENGTH-2);
      n=split(blk, a, "|");
      s=1;
      if (n>=3 && a[1] ~ /^[0-9]+$/) s=2;
      if (s<=n && a[s]!="") ua=a[s]; else ua="-";
      if (s+1<=n && a[s+1]!="") ref=a[s+1]; else ref="-";
    }

    req=$reqstart;
    for (j=reqstart+1;j<=NF;j++) req=req" "$j;
    gsub(/"/,"",req);

    if (req ~ /(^| )\/(haproxy_health|haproxy_ready)( |$)/) next;
    print ip" - - "$2" \""req"\" "$6" "$7" \""ref"\" \""ua"\"";
  }
}