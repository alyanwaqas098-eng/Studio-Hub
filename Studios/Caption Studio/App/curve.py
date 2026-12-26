import bisect
class PchipInterpolator:
    def __init__(self,x,y):
        self.x=x; self.y=y
        d=[(y[i+1]-y[i])/(x[i+1]-x[i]) for i in range(len(x)-1)]
        self.m=[d[0]]+[2*a*b/(a+b) if a*b>0 else 0 for a,b in zip(d,d[1:])]+[d[-1]]
    def __call__(self,t):
        i=min(len(self.x)-2,max(0,bisect.bisect_right(self.x,t)-1))
        h=self.x[i+1]-self.x[i]; u=(t-self.x[i])/h
        return self.y[i]+u*u*(3-2*u)*(self.y[i+1]-self.y[i])+h*u*(1-u)*((1-u)*self.m[i]-u*self.m[i+1])