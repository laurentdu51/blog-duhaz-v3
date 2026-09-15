{
  if ($6 ~ /^[0-9]+$/ && $NF ~ /\"/) {
    ip=$1; sub(":.*","",ip);
    sub(/\.[0-9]+\]/,"]",$2);
    req=$13; for(i=14;i<=NF;i++) req=req" "$i; gsub(/"/,"",req);
    if (req ~ /(^| )\/(haproxy_health|haproxy_ready)( |$)/) next;
    print ip" - - "$2" \""req"\" "$6" "$7" - -";
  }
}
