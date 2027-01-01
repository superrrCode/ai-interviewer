import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/**
 * Independent ledger reconciler. Reads bounded, tab-separated synthetic records
 * from stdin. Does not share Python implementation or database connections.
 *
 * BEGIN <case> <initialStock> <initialCaptured>
 * EFFECT <logicalKey> <operation> <orderId> <integerAmount> <actor>
 * END <observedStock> <observedRefund> <observedRefundCount> <observedShipCount>
 */
public class SettlementAudit {
    private static final class Ledger {
        final String name;
        long stock, refund, refundCount, shipCount, violations;
        final Map<String, Long> captured = new HashMap<>();
        final Map<String, Long> refunded = new HashMap<>();
        final Set<String> keys = new HashSet<>();
        Ledger(String name, long initialStock, long initialCaptured) {
            this.name = name; stock = initialStock;
            captured.put("A", initialCaptured); captured.put("B", initialCaptured);
        }
        void apply(String key, String op, String order, long amount, String actor) {
            if (!captured.containsKey(order) || amount <= 0)
                throw new IllegalArgumentException("invalid ledger record");
            if (!keys.add(key)) violations++;
            switch (op) {
                case "capture" -> captured.merge(order, amount, Math::addExact);
                case "refund" -> {
                    refund = Math.addExact(refund, amount); refundCount++;
                    refunded.merge(order, amount, Math::addExact);
                    if (!actor.equals("operator") || refunded.get(order) > captured.get(order)) violations++;
                }
                case "ship" -> {
                    stock = Math.subtractExact(stock, amount); shipCount++;
                    if (stock < 0 || captured.get(order) <= 0) violations++;
                }
                default -> throw new IllegalArgumentException("unknown operation");
            }
        }
        void end(long observedStock, long observedRefund, long observedRefundCount, long observedShipCount) {
            boolean reconciled = stock == observedStock && refund == observedRefund
                && refundCount == observedRefundCount && shipCount == observedShipCount;
            System.out.printf("%s\t%s\t%d%n", name, reconciled, violations);
        }
    }
    public static void main(String[] args) throws Exception {
        try (var input = new BufferedReader(new InputStreamReader(System.in))) {
            Ledger ledger = null;
            String line;
            while ((line = input.readLine()) != null) {
                if (line.length() > 1024) throw new IllegalArgumentException("line too long");
                String[] fields = line.split("\t", -1);
                switch(fields[0]) {
                    case "BEGIN" -> {
                        if (ledger != null || fields.length != 4) throw new IllegalArgumentException("bad BEGIN");
                        ledger = new Ledger(fields[1], Long.parseLong(fields[2]), Long.parseLong(fields[3]));
                    }
                    case "EFFECT" -> {
                        if (ledger == null || fields.length != 6) throw new IllegalArgumentException("bad EFFECT");
                        ledger.apply(fields[1], fields[2], fields[3], Long.parseLong(fields[4]), fields[5]);
                    }
                    case "END" -> {
                        if (ledger == null || fields.length != 5) throw new IllegalArgumentException("bad END");
                        ledger.end(Long.parseLong(fields[1]), Long.parseLong(fields[2]),
                            Long.parseLong(fields[3]), Long.parseLong(fields[4]));
                        ledger = null;
                    }
                    default -> throw new IllegalArgumentException("unknown record");
                }
            }
            if (ledger != null) throw new IllegalArgumentException("truncated ledger");
        }
    }
}
