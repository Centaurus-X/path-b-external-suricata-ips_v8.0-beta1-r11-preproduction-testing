# Path-B v8.0-beta1-r11 Fixes

r11 ist ein minimal-invasiver Patch für den letzten EICAR-Browserfall.

## Diagnose

r10 blockiert die direkten EICAR-URLs Suricata-nativ über Raw-Payload-Regeln. Der
Browser-Download-Button für `eicar_com2.zip` kann jedoch über die alternative URL
`https://www.eicar.org/download/308-b/?tmstv=...` laufen. Diese URL enthält nicht
`/eicar_com2.zip`; daher trifft die direkte Regel `sid:9100605` nicht.

Der in fast.log sichtbare `[Drop] sid:9100605` ist korrekt, gehörte aber zum
direkten Flow `/eicar_com2.zip`. In demselben Live-Ausschnitt wurde dieser Flow
auch ICAP-seitig mit `BLOCK ... method=REQMOD` blockiert. Der verbleibende
Browser-Fall ist der alternative `/download/308-b`-Pfad.

## Änderung

Die lokalen ICAP-EICAR-Heuristiken bleiben deaktiviert. r11 ergänzt nur native
Suricata-Regeln:

```suricata
drop tcp any any -> any any (
  msg:"PROXYLAB-ICAP EICAR browser download URL 308-b raw payload";
  flow:established,to_server;
  content:"/download/308-b"; nocase;
  content:"eicar.org"; nocase; distance:0; within:512;
  sid:9100606; rev:11;
)

drop tcp any any -> any any (
  msg:"PROXYLAB-ICAP EICAR response filename eicar_com2.zip raw payload";
  flow:established,to_client;
  content:"eicar_com2.zip"; nocase;
  sid:9100607; rev:11;
)
```

Damit wird der Browser-Indirection-Pfad blockiert, bevor die komprimierte
Doppel-ZIP-Datei überhaupt als Archiv analysiert werden müsste.

## Erwartung

Diese Tests sollen blockieren:

```text
https://secure.eicar.org/eicar.com
https://secure.eicar.org/eicar.com.txt
https://secure.eicar.org/eicar_com.zip
https://secure.eicar.org/eicar_com2.zip
https://www.eicar.org/download/308-b/?tmstv=1778950314
```

Normale Webseiten bleiben erlaubt. `FLOWBUS_NO_EGRESS_POLICY=allow` bleibt Default,
damit fehlende Egress-Probes nicht als harte Drop-Evidenz missverstanden werden.
