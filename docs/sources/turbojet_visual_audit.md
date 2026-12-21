# Turbojet visual and archival retrieval audit

Checked 2026-10-11. Evidence for internal review; no copyrighted source pages reproduced in deliverables.

## Englar public PDF

URL: https://www.jmaireland.com/build%20your%20own%20turbine.pdf

Retrieved through Wolfram `URLRead[URL,"BodyByteArray"]`: 2,473,660 bytes. PDF import returned 16 physical pages. `ImportByteArray[bytes,{"PDF","PageImages",n}]` successfully returned actual rendered page images. Page 1 was inspected individually; all 16 pages were inspected in a four-column contact sheet. The PDF contains overview cross-sections, photographs, explanatory paragraphs and parts lists. It does not contain the full dimensioned component drawings and liner/NGV templates referenced by its instructions. No full source-page image is saved or redistributed here.

PDF `AttachmentNames` returned an empty list. `URLs` and `Hyperlinks` returned the printed original site, parts vendors, starter/balancer/ECU links and mail addresses, but no DWG, DXF, ZIP or drawing-package link. Metadata identifies author Dave Johansen (PDF file creator metadata, distinct from article byline Bob Englar), creation 2010-12-16, modification 2011-10-22, Bullzip PDF Printer.

Original page `http://sv-precious-moments.com/xbob.htm` returned proxy HTTP 503 in this environment. This result alone does not establish that the website is permanently gone. Wayback CDX yielded successful HTML captures in 2010 and 2013. The raw 2013 capture was retrieved successfully:

https://web.archive.org/web/20131231235149id_/http://sv-precious-moments.com:80/xbob.htm

Parsed all href attributes and CAD-related context. There is no CAD/package download href in that captured page. Several image anchors instead point to author-local `file:///C:/Documents...` paths; others point to 5bears build photos. The prose mentions drawings and templates without linking the needed files. A domain-wide archived-file query limited to successful DWG/DXF/ZIP/PDF URLs returned an empty list. This is a bounded search result, not proof no plan ever existed elsewhere.

## FD3/64 full manufacturing reference

RCLibrary legitimately indexes the 1994 second edition of Schreckling's *Gas Turbine Engines for Model Aircraft*, including its construction and specification chapters:

https://rclibrary.co.uk/title_details.asp?ID=2515

Its download page links to:

https://rclibrary.co.uk/download_file.asp?CID=1716&FileType=title&Filename=GasTurbineEngines_forModelAircraft_Schreckling_rclb2515.pdf&ID=2515

Both web fetch and independent remote `URLRead` return actual HTTP 404 from the IIS/ASP.NET server. Headers show an HTML error response, not a PDF; this is a server retrieval failure rather than merely the web tool refusing a large PDF.

A third-party OCR mirror of the 2003 book exposes the author's compressor reference parameter table. Original dimensioned manufacturing sheets have not been visually checked there, and redistribution permission for a complete book has not been established. Its OCR values are marked as reference-only in `turbojet_source.json`; they must not be assembled into a supposedly complete running-engine manufacturing package.

Concrete remaining blocker: obtain and verify one consistent original FD3/64 manufacturing drawing revision covering compressor base/cover/blade slots/bushes and carbon reinforcement, shaft/bearing fits, turbine and NGV profiles, combustor hole maps and hot clearances. The legitimate source reference is identifiable, but a complete accessible and verified drawing package was not acquired. Current directly fabricated rotor CAD, 600-second endurance evidence and a procurement total below KRW 500,000 also remain unverified.
