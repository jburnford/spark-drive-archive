# Timber Trades Journal layer: ingest report

Source graph: British Timber Trade Knowledge Graph, 1874-1900, built 2026-07-03, 158,918 shipment records.

- Routes: 30,162 origin-arrival-year rows, 124,192 shipments, 417 origin ports and 160 arrival ports.
- Product forms: 52; 98.3% of arriving cargo mentions are of a form linked to a concept.
- Ports used: 517; 452 linked to Wikidata, 481 with a point.

The source's own caveats apply: counts are shipments, never quantities; even years from 1876 to 1892 are nearly absent because the volumes were photographed every other year; London in 1877 is not included; and about 15% of origin mentions could not be normalised to a port and are left out of the routes.

| Year | Shipments on routes |
|---|---|
| 1874 | 3,297 |
| 1875 | 2,963 |
| 1876 | 60 |
| 1877 | 3,648 |
| 1878 | 82 |
| 1879 | 5,313 |
| 1880 | 206 |
| 1881 | 10,920 |
| 1882 | 155 |
| 1883 | 12,591 |
| 1884 | 603 |
| 1885 | 11,140 |
| 1886 | 252 |
| 1887 | 11,169 |
| 1888 | 294 |
| 1889 | 11,937 |
| 1890 | 405 |
| 1891 | 9,691 |
| 1892 | 500 |
| 1893 | 9,082 |
| 1894 | 57 |
| 1895 | 9,717 |
| 1896 | 381 |
| 1897 | 9,032 |
| 1898 | 478 |
| 1899 | 9,785 |
| 1900 | 434 |

| Terms | Mapped | New concept needed |
|---|---|---|
| form | 47 | 5 |
| species | 31 | 4 |
