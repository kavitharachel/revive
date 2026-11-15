      *> REVIVE: The Seance Engine -- Kiroween 2026
      *> Reference COBOL Invoice Processor
      *> GnuCOBOL 3.2.0
      *> Compile: cobc -x invoice.cob  (with COB_CONFIG_DIR set)
      *>
      *> Input record layout (80 chars, LINE SEQUENTIAL):
      *>   Header: H + inv(6) + customer(30) + count(2) + disc4(4) + tax4(4) + filler
      *>     disc4/tax4: 4 raw digits, implied decimal after digit 2 (e.g. 1000 = 10.00%)
      *>   Item:   I + desc(20) + qty(4) + price8(8) + filler
      *>     price8: 8 raw digits, implied decimal after digit 6 (e.g. 00010000 = 100.00)
      *>
       IDENTIFICATION DIVISION.
       PROGRAM-ID. INVOICE-PROCESSOR.
       AUTHOR. REVIVE-SEANCE-ENGINE.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT INPUT-FILE  ASSIGN TO "input.dat"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT REPORT-FILE ASSIGN TO "output.txt"
               ORGANIZATION IS LINE SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  INPUT-FILE.
       01  INPUT-RECORD        PIC X(80).

       FD  REPORT-FILE.
       01  REPORT-LINE         PIC X(80).

       WORKING-STORAGE SECTION.
      *> Record type flag
       01  WS-EOF              PIC X VALUE "N".
           88 END-OF-FILE      VALUE "Y".
       01  WS-RTYPE            PIC X.

      *> Raw parsed fields (alphanumeric from input)
       01  WS-RAW-INV          PIC X(6).
       01  WS-RAW-CUST         PIC X(30).
       01  WS-RAW-COUNT        PIC X(2).
       01  WS-RAW-DISC         PIC X(4).
       01  WS-RAW-TAX          PIC X(4).
       01  WS-RAW-DESC         PIC X(20).
       01  WS-RAW-QTY          PIC X(4).
       01  WS-RAW-PRICE        PIC X(8).

      *> Numeric working fields
       01  WS-INV-NUM          PIC 9(6).
       01  WS-ITEM-COUNT       PIC 9(2).
       01  WS-DISC-RATE        PIC 99V99.   *> e.g. 10.00
       01  WS-TAX-RATE         PIC 99V99.   *> e.g. 08.50
       01  WS-QUANTITY         PIC 9(4).
       01  WS-UNIT-PRICE       PIC 9(6)V99. *> e.g. 100.00

      *> Intermediate rate helpers (integer versions for parsing)
       01  WS-DISC-INT         PIC 9(4).
       01  WS-TAX-INT          PIC 9(4).
       01  WS-PRICE-INT        PIC 9(8).
       01  WS-QTY-INT          PIC 9(4).

      *> Accumulators
       01  WS-LINE-TOTAL       PIC 9(8)V99.
       01  WS-INV-SUBTOTAL     PIC 9(8)V99.
       01  WS-DISC-AMOUNT      PIC 9(8)V99.
       01  WS-DISC-SUBTOTAL    PIC 9(8)V99.
       01  WS-TAX-AMOUNT       PIC 9(8)V99.
       01  WS-INV-TOTAL        PIC 9(8)V99.
       01  WS-GRAND-TOTAL      PIC 9(10)V99 VALUE ZERO.

      *> Counters
       01  WS-INVOICE-COUNT    PIC 9(4) VALUE ZERO.
       01  WS-ERROR-COUNT      PIC 9(4) VALUE ZERO.
       01  WS-ITEM-IDX         PIC 9(2).
       01  WS-SKIP-INV         PIC X VALUE "N".
           88 SKIP-INVOICE     VALUE "Y".

      *> Output picture clauses
       01  WS-OUT-AMT          PIC ZZZZZZ9.99.
       01  WS-OUT-RATE         PIC Z9.99.
       01  WS-OUT-COUNT        PIC ZZZ9.
       01  WS-OUT-INV          PIC 9(6).

      *> Report line builder
       01  WS-LINE             PIC X(80).
       01  WS-SEP              PIC X(80) VALUE ALL "-".

       PROCEDURE DIVISION.

       0000-MAIN.
           OPEN INPUT  INPUT-FILE
           OPEN OUTPUT REPORT-FILE
           PERFORM 1000-WRITE-HEADER
           PERFORM 9000-READ
           PERFORM UNTIL END-OF-FILE
               IF WS-RTYPE = "H"
                   PERFORM 2000-PROCESS-INVOICE
               ELSE
                   PERFORM 9000-READ
               END-IF
           END-PERFORM
           PERFORM 8000-WRITE-FOOTER
           CLOSE INPUT-FILE
           CLOSE REPORT-FILE
           STOP RUN.

      *>════════════════════════════════════════════════════════════
       1000-WRITE-HEADER.
           MOVE WS-SEP TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE SPACES TO WS-LINE
           STRING "  REVIVE INVOICE PROCESSING SYSTEM"
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE SPACES TO WS-LINE
           STRING "  Kiroween 2026 -- Resurrection Category"
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-SEP TO REPORT-LINE
           WRITE REPORT-LINE.

      *>════════════════════════════════════════════════════════════
       2000-PROCESS-INVOICE.
           MOVE ZERO TO WS-INV-SUBTOTAL
           MOVE "N"  TO WS-SKIP-INV
           PERFORM 2100-PARSE-HEADER
           PERFORM 2200-VALIDATE-HEADER
           IF SKIP-INVOICE
               ADD 1 TO WS-ERROR-COUNT
               PERFORM 9000-READ
               EXIT PARAGRAPH
           END-IF
           ADD 1 TO WS-INVOICE-COUNT
           PERFORM 2300-WRITE-INV-HEADER
           PERFORM VARYING WS-ITEM-IDX FROM 1 BY 1
               UNTIL WS-ITEM-IDX > WS-ITEM-COUNT
               PERFORM 9000-READ
               IF END-OF-FILE
                   EXIT PERFORM
               END-IF
               IF WS-RTYPE = "I"
                   PERFORM 3000-PROCESS-ITEM
               END-IF
           END-PERFORM
           PERFORM 4000-COMPUTE-TOTALS
           PERFORM 4100-WRITE-INV-FOOTER
           PERFORM 9000-READ.

      *>────────────────────────────────────────────────────────────
       2100-PARSE-HEADER.
           MOVE INPUT-RECORD(2:6)  TO WS-RAW-INV
           MOVE INPUT-RECORD(8:30) TO WS-RAW-CUST
           MOVE INPUT-RECORD(38:2) TO WS-RAW-COUNT
           MOVE INPUT-RECORD(40:4) TO WS-RAW-DISC
           MOVE INPUT-RECORD(44:4) TO WS-RAW-TAX
           MOVE FUNCTION NUMVAL(WS-RAW-INV)   TO WS-INV-NUM
           MOVE FUNCTION NUMVAL(WS-RAW-COUNT) TO WS-ITEM-COUNT
           MOVE FUNCTION NUMVAL(WS-RAW-DISC)  TO WS-DISC-INT
           MOVE FUNCTION NUMVAL(WS-RAW-TAX)   TO WS-TAX-INT
           COMPUTE WS-DISC-RATE = WS-DISC-INT / 100
           COMPUTE WS-TAX-RATE  = WS-TAX-INT  / 100.

      *>────────────────────────────────────────────────────────────
       2200-VALIDATE-HEADER.
           IF FUNCTION TRIM(WS-RAW-CUST) = SPACES
               MOVE WS-INV-NUM TO WS-OUT-INV
               MOVE SPACES TO WS-LINE
               STRING "  ERROR INV#" WS-OUT-INV
                      ": EMPTY CUSTOMER NAME -- SKIPPED"
                      DELIMITED SIZE INTO WS-LINE
               MOVE WS-LINE TO REPORT-LINE
               WRITE REPORT-LINE
               MOVE "Y" TO WS-SKIP-INV
               EXIT PARAGRAPH
           END-IF
           IF WS-DISC-RATE > 100
               MOVE WS-INV-NUM TO WS-OUT-INV
               MOVE SPACES TO WS-LINE
               STRING "  ERROR INV#" WS-OUT-INV
                      ": DISCOUNT > 100% -- SKIPPED"
                      DELIMITED SIZE INTO WS-LINE
               MOVE WS-LINE TO REPORT-LINE
               WRITE REPORT-LINE
               MOVE "Y" TO WS-SKIP-INV
           END-IF.

      *>────────────────────────────────────────────────────────────
       2300-WRITE-INV-HEADER.
           MOVE WS-SEP TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-INV-NUM   TO WS-OUT-INV
           MOVE SPACES TO WS-LINE
           STRING "  Invoice: " WS-OUT-INV
                  "  Customer: " FUNCTION TRIM(WS-RAW-CUST)
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-DISC-RATE TO WS-OUT-RATE
           MOVE SPACES TO WS-LINE
           STRING "  Discount: " WS-OUT-RATE "%"
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-TAX-RATE TO WS-OUT-RATE
           MOVE SPACES TO WS-LINE
           STRING "  Tax rate: " WS-OUT-RATE "%"
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE "  Items:"   TO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE.

      *>════════════════════════════════════════════════════════════
       3000-PROCESS-ITEM.
           MOVE INPUT-RECORD(2:20) TO WS-RAW-DESC
           MOVE INPUT-RECORD(22:4) TO WS-RAW-QTY
           MOVE INPUT-RECORD(26:8) TO WS-RAW-PRICE
           MOVE FUNCTION NUMVAL(WS-RAW-QTY)   TO WS-QTY-INT
           MOVE FUNCTION NUMVAL(WS-RAW-PRICE) TO WS-PRICE-INT
           MOVE WS-QTY-INT TO WS-QUANTITY
           COMPUTE WS-UNIT-PRICE = WS-PRICE-INT / 100

           IF WS-QUANTITY = ZERO
               MOVE SPACES TO WS-LINE
               STRING "    WARN: '"
                      FUNCTION TRIM(WS-RAW-DESC)
                      "' QTY=0, SKIPPED"
                      DELIMITED SIZE INTO WS-LINE
               MOVE WS-LINE TO REPORT-LINE
               WRITE REPORT-LINE
               EXIT PARAGRAPH
           END-IF

           COMPUTE WS-LINE-TOTAL ROUNDED =
               WS-QUANTITY * WS-UNIT-PRICE

           ADD WS-LINE-TOTAL TO WS-INV-SUBTOTAL

           MOVE WS-LINE-TOTAL TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "    " FUNCTION TRIM(WS-RAW-DESC)
                  "  qty=" WS-RAW-QTY
                  "  total=" WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE.

      *>════════════════════════════════════════════════════════════
       4000-COMPUTE-TOTALS.
           IF WS-INV-SUBTOTAL > 999999.99
               MOVE WS-INV-NUM TO WS-OUT-INV
               MOVE SPACES TO WS-LINE
               STRING "  OVERFLOW INV#" WS-OUT-INV
                      ": SUBTOTAL EXCEEDS MAX"
                      DELIMITED SIZE INTO WS-LINE
               MOVE WS-LINE TO REPORT-LINE
               WRITE REPORT-LINE
               ADD 1 TO WS-ERROR-COUNT
               SUBTRACT 1 FROM WS-INVOICE-COUNT
               MOVE ZERO TO WS-INV-TOTAL
               EXIT PARAGRAPH
           END-IF
           COMPUTE WS-DISC-AMOUNT ROUNDED =
               WS-INV-SUBTOTAL * WS-DISC-RATE / 100
           COMPUTE WS-DISC-SUBTOTAL ROUNDED =
               WS-INV-SUBTOTAL - WS-DISC-AMOUNT
           COMPUTE WS-TAX-AMOUNT ROUNDED =
               WS-DISC-SUBTOTAL * WS-TAX-RATE / 100
           COMPUTE WS-INV-TOTAL =
               WS-DISC-SUBTOTAL + WS-TAX-AMOUNT
           ADD WS-INV-TOTAL TO WS-GRAND-TOTAL.

      *>────────────────────────────────────────────────────────────
       4100-WRITE-INV-FOOTER.
           MOVE WS-INV-SUBTOTAL  TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "  Subtotal:        " WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE

           MOVE WS-DISC-AMOUNT TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "  Discount amount: " WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE

           MOVE WS-DISC-SUBTOTAL TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "  After discount:  " WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE

           MOVE WS-TAX-AMOUNT TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "  Tax amount:      " WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE

           MOVE WS-INV-TOTAL TO WS-OUT-AMT
           MOVE SPACES TO WS-LINE
           STRING "  TOTAL:           " WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE.

      *>════════════════════════════════════════════════════════════
       8000-WRITE-FOOTER.
           MOVE WS-SEP TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-GRAND-TOTAL   TO WS-OUT-AMT
           MOVE WS-INVOICE-COUNT TO WS-OUT-COUNT
           MOVE SPACES TO WS-LINE
           STRING "  GRAND TOTAL (" WS-OUT-COUNT " invoices): "
                  WS-OUT-AMT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-ERROR-COUNT TO WS-OUT-COUNT
           MOVE SPACES TO WS-LINE
           STRING "  Errors/warnings: " WS-OUT-COUNT
                  DELIMITED SIZE INTO WS-LINE
           MOVE WS-LINE TO REPORT-LINE
           WRITE REPORT-LINE
           MOVE WS-SEP TO REPORT-LINE
           WRITE REPORT-LINE.

      *>════════════════════════════════════════════════════════════
       9000-READ.
           READ INPUT-FILE INTO INPUT-RECORD
               AT END     MOVE "Y" TO WS-EOF
               NOT AT END MOVE INPUT-RECORD(1:1) TO WS-RTYPE
           END-READ.
