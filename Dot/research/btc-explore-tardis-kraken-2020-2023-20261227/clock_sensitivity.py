"""Post-primary, diagnostic only; exclude exchange>provider-receipt rows."""
import expansion
from base_analysis import Day,load
class StrictDay(Day):
    def unique(self,i):
        return super().unique(i) and self.exchange[i]<=self.receipt[i]
def strict_load(row):
    d=load(row)
    return StrictDay(d.start,d.receipt,d.exchange,d.price)
expansion.load=strict_load
expansion.run()
