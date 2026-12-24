// SPDX-License-Identifier: GPL-3.0-or-later
// Times Eigen on the grid matrix of solve/solver_tests.blood: solve_oracle.sh solve_time.cc -o t && ./t 320
#include <Eigen/Sparse>
#include <chrono>
#include <cstdio>
#include <vector>
using namespace Eigen; using SM=SparseMatrix<double>;
static double now(){return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();}
int main(int c,char**v){int n=atoi(v[1]);int N=n*n;std::vector<Triplet<double>>t;
 auto id=[&](int x,int y){return y*n+x;};
 for(int y=0;y<n;y++)for(int x=0;x<n;x++){double s=0;for(int k=0;k<8;k++){static int dx[]={1,-1,0,0,1,-1,1,-1},dy[]={0,0,1,-1,1,-1,-1,1};int X=x+dx[k],Y=y+dy[k];if(X<0||Y<0||X>=n||Y>=n)continue;double w=0.5+((x*7+y*13+k*3)%11)*0.05;t.push_back({id(x,y),id(X,Y),-w});s+=w;}t.push_back({id(x,y),id(x,y),s+0.1});}
 SM M(N,N);M.setFromTriplets(t.begin(),t.end());SM A=M.transpose()*M;
 VectorXd b=VectorXd::LinSpaced(N,-1,1);
 for(int k=0;k<2;k++){SM&B=k?M:A;double t0=now();SparseLU<SM> lu;lu.compute(B);double t1=now();VectorXd x=lu.solve(b);double t2=now();
 printf("%s N=%d nnz=%ld LU factor %.3f solve %.4f nnzL %ld nnzU %ld res %.2e\n",k?"M":"MtM",N,(long)B.nonZeros(),t1-t0,t2-t1,(long)lu.nnzL(),(long)lu.nnzU(),(B*x-b).norm()/b.norm());}
 {double t0=now();SimplicialLDLT<SM> l;l.compute(A);double t1=now();VectorXd x=l.solve(b);double t2=now();printf("LDLT factor %.3f solve %.4f nnzL %ld res %.2e\n",t1-t0,t2-t1,(long)l.matrixL().nestedExpression().nonZeros(),(A*x-b).norm()/b.norm());}
}
