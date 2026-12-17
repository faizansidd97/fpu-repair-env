// Smoke test: a few ordinary operations on each of the twelve modules, sink always
// ready, operands held after they are taken.
// Run: iverilog -g2005 -o /tmp/smoke tb/tb_smoke.v rtl/*.v && vvp -n /tmp/smoke
`timescale 1ns/1ps
module tb_smoke;
  reg clk = 0;
  reg rst = 1;
  integer fails = 0;
  always #5 clk = ~clk;

  reg [31:0] add32_a = 0;
  reg add32_a_stb = 0;
  wire add32_a_ack, add32_z_stb;
  wire [31:0] add32_z;
  reg [31:0] add32_b = 0;
  reg add32_b_stb = 0;
  wire add32_b_ack;
  adder u_add32(.input_a(add32_a), .input_a_stb(add32_a_stb), .input_a_ack(add32_a_ack), .input_b(add32_b), .input_b_stb(add32_b_stb), .input_b_ack(add32_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(add32_z), .output_z_stb(add32_z_stb));

  task check_add32;
    input [31:0] a; input [31:0] b; input [31:0] want;
    begin
      @(negedge clk); add32_a = a; add32_a_stb = 1;
      while (!add32_a_ack) @(negedge clk);
      @(negedge clk); add32_a_stb = 0;
      add32_b = b; add32_b_stb = 1;
      while (!add32_b_ack) @(negedge clk);
      @(negedge clk); add32_b_stb = 0;
      while (!add32_z_stb) @(negedge clk);
      if (add32_z !== want) begin
        fails = fails + 1;
        $display("FAIL adder(%h, %h) = %h, expected %h", a, b, add32_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [31:0] mul32_a = 0;
  reg mul32_a_stb = 0;
  wire mul32_a_ack, mul32_z_stb;
  wire [31:0] mul32_z;
  reg [31:0] mul32_b = 0;
  reg mul32_b_stb = 0;
  wire mul32_b_ack;
  multiplier u_mul32(.input_a(mul32_a), .input_a_stb(mul32_a_stb), .input_a_ack(mul32_a_ack), .input_b(mul32_b), .input_b_stb(mul32_b_stb), .input_b_ack(mul32_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(mul32_z), .output_z_stb(mul32_z_stb));

  task check_mul32;
    input [31:0] a; input [31:0] b; input [31:0] want;
    begin
      @(negedge clk); mul32_a = a; mul32_a_stb = 1;
      while (!mul32_a_ack) @(negedge clk);
      @(negedge clk); mul32_a_stb = 0;
      mul32_b = b; mul32_b_stb = 1;
      while (!mul32_b_ack) @(negedge clk);
      @(negedge clk); mul32_b_stb = 0;
      while (!mul32_z_stb) @(negedge clk);
      if (mul32_z !== want) begin
        fails = fails + 1;
        $display("FAIL multiplier(%h, %h) = %h, expected %h", a, b, mul32_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [31:0] div32_a = 0;
  reg div32_a_stb = 0;
  wire div32_a_ack, div32_z_stb;
  wire [31:0] div32_z;
  reg [31:0] div32_b = 0;
  reg div32_b_stb = 0;
  wire div32_b_ack;
  divider u_div32(.input_a(div32_a), .input_a_stb(div32_a_stb), .input_a_ack(div32_a_ack), .input_b(div32_b), .input_b_stb(div32_b_stb), .input_b_ack(div32_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(div32_z), .output_z_stb(div32_z_stb));

  task check_div32;
    input [31:0] a; input [31:0] b; input [31:0] want;
    begin
      @(negedge clk); div32_a = a; div32_a_stb = 1;
      while (!div32_a_ack) @(negedge clk);
      @(negedge clk); div32_a_stb = 0;
      div32_b = b; div32_b_stb = 1;
      while (!div32_b_ack) @(negedge clk);
      @(negedge clk); div32_b_stb = 0;
      while (!div32_z_stb) @(negedge clk);
      if (div32_z !== want) begin
        fails = fails + 1;
        $display("FAIL divider(%h, %h) = %h, expected %h", a, b, div32_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] add64_a = 0;
  reg add64_a_stb = 0;
  wire add64_a_ack, add64_z_stb;
  wire [63:0] add64_z;
  reg [63:0] add64_b = 0;
  reg add64_b_stb = 0;
  wire add64_b_ack;
  double_adder u_add64(.input_a(add64_a), .input_a_stb(add64_a_stb), .input_a_ack(add64_a_ack), .input_b(add64_b), .input_b_stb(add64_b_stb), .input_b_ack(add64_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(add64_z), .output_z_stb(add64_z_stb));

  task check_add64;
    input [63:0] a; input [63:0] b; input [63:0] want;
    begin
      @(negedge clk); add64_a = a; add64_a_stb = 1;
      while (!add64_a_ack) @(negedge clk);
      @(negedge clk); add64_a_stb = 0;
      add64_b = b; add64_b_stb = 1;
      while (!add64_b_ack) @(negedge clk);
      @(negedge clk); add64_b_stb = 0;
      while (!add64_z_stb) @(negedge clk);
      if (add64_z !== want) begin
        fails = fails + 1;
        $display("FAIL double_adder(%h, %h) = %h, expected %h", a, b, add64_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] mul64_a = 0;
  reg mul64_a_stb = 0;
  wire mul64_a_ack, mul64_z_stb;
  wire [63:0] mul64_z;
  reg [63:0] mul64_b = 0;
  reg mul64_b_stb = 0;
  wire mul64_b_ack;
  double_multiplier u_mul64(.input_a(mul64_a), .input_a_stb(mul64_a_stb), .input_a_ack(mul64_a_ack), .input_b(mul64_b), .input_b_stb(mul64_b_stb), .input_b_ack(mul64_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(mul64_z), .output_z_stb(mul64_z_stb));

  task check_mul64;
    input [63:0] a; input [63:0] b; input [63:0] want;
    begin
      @(negedge clk); mul64_a = a; mul64_a_stb = 1;
      while (!mul64_a_ack) @(negedge clk);
      @(negedge clk); mul64_a_stb = 0;
      mul64_b = b; mul64_b_stb = 1;
      while (!mul64_b_ack) @(negedge clk);
      @(negedge clk); mul64_b_stb = 0;
      while (!mul64_z_stb) @(negedge clk);
      if (mul64_z !== want) begin
        fails = fails + 1;
        $display("FAIL double_multiplier(%h, %h) = %h, expected %h", a, b, mul64_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] div64_a = 0;
  reg div64_a_stb = 0;
  wire div64_a_ack, div64_z_stb;
  wire [63:0] div64_z;
  reg [63:0] div64_b = 0;
  reg div64_b_stb = 0;
  wire div64_b_ack;
  double_divider u_div64(.input_a(div64_a), .input_a_stb(div64_a_stb), .input_a_ack(div64_a_ack), .input_b(div64_b), .input_b_stb(div64_b_stb), .input_b_ack(div64_b_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(div64_z), .output_z_stb(div64_z_stb));

  task check_div64;
    input [63:0] a; input [63:0] b; input [63:0] want;
    begin
      @(negedge clk); div64_a = a; div64_a_stb = 1;
      while (!div64_a_ack) @(negedge clk);
      @(negedge clk); div64_a_stb = 0;
      div64_b = b; div64_b_stb = 1;
      while (!div64_b_ack) @(negedge clk);
      @(negedge clk); div64_b_stb = 0;
      while (!div64_z_stb) @(negedge clk);
      if (div64_z !== want) begin
        fails = fails + 1;
        $display("FAIL double_divider(%h, %h) = %h, expected %h", a, b, div64_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [31:0] i2f_a = 0;
  reg i2f_a_stb = 0;
  wire i2f_a_ack, i2f_z_stb;
  wire [31:0] i2f_z;
  int_to_float u_i2f(.input_a(i2f_a), .input_a_stb(i2f_a_stb), .input_a_ack(i2f_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(i2f_z), .output_z_stb(i2f_z_stb));

  task check_i2f;
    input [31:0] a; input [31:0] want;
    begin
      @(negedge clk); i2f_a = a; i2f_a_stb = 1;
      while (!i2f_a_ack) @(negedge clk);
      @(negedge clk); i2f_a_stb = 0;
      while (!i2f_z_stb) @(negedge clk);
      if (i2f_z !== want) begin
        fails = fails + 1;
        $display("FAIL int_to_float(%h) = %h, expected %h", a, i2f_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] l2d_a = 0;
  reg l2d_a_stb = 0;
  wire l2d_a_ack, l2d_z_stb;
  wire [63:0] l2d_z;
  long_to_double u_l2d(.input_a(l2d_a), .input_a_stb(l2d_a_stb), .input_a_ack(l2d_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(l2d_z), .output_z_stb(l2d_z_stb));

  task check_l2d;
    input [63:0] a; input [63:0] want;
    begin
      @(negedge clk); l2d_a = a; l2d_a_stb = 1;
      while (!l2d_a_ack) @(negedge clk);
      @(negedge clk); l2d_a_stb = 0;
      while (!l2d_z_stb) @(negedge clk);
      if (l2d_z !== want) begin
        fails = fails + 1;
        $display("FAIL long_to_double(%h) = %h, expected %h", a, l2d_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [31:0] f2i_a = 0;
  reg f2i_a_stb = 0;
  wire f2i_a_ack, f2i_z_stb;
  wire [31:0] f2i_z;
  float_to_int u_f2i(.input_a(f2i_a), .input_a_stb(f2i_a_stb), .input_a_ack(f2i_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(f2i_z), .output_z_stb(f2i_z_stb));

  task check_f2i;
    input [31:0] a; input [31:0] want;
    begin
      @(negedge clk); f2i_a = a; f2i_a_stb = 1;
      while (!f2i_a_ack) @(negedge clk);
      @(negedge clk); f2i_a_stb = 0;
      while (!f2i_z_stb) @(negedge clk);
      if (f2i_z !== want) begin
        fails = fails + 1;
        $display("FAIL float_to_int(%h) = %h, expected %h", a, f2i_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] d2l_a = 0;
  reg d2l_a_stb = 0;
  wire d2l_a_ack, d2l_z_stb;
  wire [63:0] d2l_z;
  double_to_long u_d2l(.input_a(d2l_a), .input_a_stb(d2l_a_stb), .input_a_ack(d2l_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(d2l_z), .output_z_stb(d2l_z_stb));

  task check_d2l;
    input [63:0] a; input [63:0] want;
    begin
      @(negedge clk); d2l_a = a; d2l_a_stb = 1;
      while (!d2l_a_ack) @(negedge clk);
      @(negedge clk); d2l_a_stb = 0;
      while (!d2l_z_stb) @(negedge clk);
      if (d2l_z !== want) begin
        fails = fails + 1;
        $display("FAIL double_to_long(%h) = %h, expected %h", a, d2l_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [31:0] f2d_a = 0;
  reg f2d_a_stb = 0;
  wire f2d_a_ack, f2d_z_stb;
  wire [63:0] f2d_z;
  float_to_double u_f2d(.input_a(f2d_a), .input_a_stb(f2d_a_stb), .input_a_ack(f2d_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(f2d_z), .output_z_stb(f2d_z_stb));

  task check_f2d;
    input [31:0] a; input [63:0] want;
    begin
      @(negedge clk); f2d_a = a; f2d_a_stb = 1;
      while (!f2d_a_ack) @(negedge clk);
      @(negedge clk); f2d_a_stb = 0;
      while (!f2d_z_stb) @(negedge clk);
      if (f2d_z !== want) begin
        fails = fails + 1;
        $display("FAIL float_to_double(%h) = %h, expected %h", a, f2d_z, want);
      end
      @(negedge clk);
    end
  endtask

  reg [63:0] d2f_a = 0;
  reg d2f_a_stb = 0;
  wire d2f_a_ack, d2f_z_stb;
  wire [31:0] d2f_z;
  double_to_float u_d2f(.input_a(d2f_a), .input_a_stb(d2f_a_stb), .input_a_ack(d2f_a_ack), .output_z_ack(1'b1), .clk(clk), .rst(rst), .output_z(d2f_z), .output_z_stb(d2f_z_stb));

  task check_d2f;
    input [63:0] a; input [31:0] want;
    begin
      @(negedge clk); d2f_a = a; d2f_a_stb = 1;
      while (!d2f_a_ack) @(negedge clk);
      @(negedge clk); d2f_a_stb = 0;
      while (!d2f_z_stb) @(negedge clk);
      if (d2f_z !== want) begin
        fails = fails + 1;
        $display("FAIL double_to_float(%h) = %h, expected %h", a, d2f_z, want);
      end
      @(negedge clk);
    end
  endtask

  initial begin
    repeat (3) @(negedge clk);
    rst = 0;
    check_add32(32'hc1a54f6a, 32'h3e85ca12, 32'hc1a33842);
    check_add32(32'hbb999ccb, 32'h3d7389a5, 32'h3d60560c);
    check_add32(32'hc01f7469, 32'h3bc0d8f6, 32'hc01f13fd);
    check_add32(32'h3c4da3c4, 32'h403d54a0, 32'h403e2244);
    check_mul32(32'h415d574d, 32'hbc122d63, 32'hbdfcc610);
    check_mul32(32'hc3304722, 32'hbd4385fc, 32'h4106a271);
    check_mul32(32'h3fc43593, 32'hbfea7135, 32'hc033afbd);
    check_mul32(32'hc1214103, 32'h3f9ca238, 32'hc1455398);
    check_div32(32'h3bc53925, 32'hc2d0a2a0, 32'hb871ff48);
    check_div32(32'h3f1837e8, 32'h3f8fb458, 32'h3f079560);
    check_div32(32'hbdaa88ce, 32'h3d2b8b74, 32'hbffe7e03);
    check_div32(32'h3de042a5, 32'hc1399626, 32'hbc1aac6d);
    check_add64(64'hc022e87864d2dc4f, 64'hbf72626d9c07235e, 64'hc022eac4b2865d33);
    check_add64(64'hc04077cafcedf0fd, 64'hbf8fe217c744d945, 64'hc04079c91e6a654b);
    check_add64(64'hc068ec536e6b30bd, 64'h3fe5f066609ffb2b, 64'hc068d663080a90c2);
    check_add64(64'hbfecbed572286d51, 64'h3fdd019b43206e71, 64'hbfdc7c0fa1306c31);
    check_mul64(64'h400b6671eec60e41, 64'h3f99225c9bbc740b, 64'h3fb5857527799122);
    check_mul64(64'hc00a73472f57ebf3, 64'h3fcd9c938eac914c, 64'hbfe879e4756bab88);
    check_mul64(64'hc05d5d669ba4fd92, 64'h404b41cbccbb16a5, 64'hc0b9032f5021652c);
    check_mul64(64'hbf72fd0356d1afed, 64'hc00cc377a6632d78, 64'h3f91115fb7f04da3);
    check_div64(64'hbf736858b16eacf5, 64'h3f8a2003bf2ed1ac, 64'hbfd7c59de621c417);
    check_div64(64'hc02880f7e6c650df, 64'hc06acb51e95bfe21, 64'h3fad43ba4542addf);
    check_div64(64'hbfd59e2d0d9f60cd, 64'hbfa46baefb97ec94, 64'h4020f024aeb9862d);
    check_div64(64'hc050a7bcdf86b95c, 64'hbfdb8efbe0304f8f, 64'h406356e7220f8a82);
    check_i2f(32'hffffff11, 32'hc36f0000);
    check_i2f(32'hfffffc1f, 32'hc4784000);
    check_i2f(32'h000014b3, 32'h45a59800);
    check_i2f(32'hfffe9d06, 32'hc7b17d00);
    check_l2d(64'h000000015e50fe2e, 64'h41f5e50fe2e00000);
    check_l2d(64'hfffff9d83c9fe4de, 64'hc2989f0d806c8800);
    check_l2d(64'hfffffffffff88f83, 64'hc11dc1f400000000);
    check_l2d(64'hffffffffffffffe4, 64'hc03c000000000000);
    check_f2i(32'h42e5788f, 32'h00000072);
    check_f2i(32'h475a23a3, 32'h0000da23);
    check_f2i(32'hbfdee9c4, 32'hffffffff);
    check_f2i(32'hc85b1e0d, 32'hfffc9388);
    check_d2l(64'h405e1f2d7f424e9c, 64'h0000000000000078);
    check_d2l(64'hc10037b42032fa39, 64'hfffffffffffdf90a);
    check_d2l(64'hc01300f8f81685b1, 64'hfffffffffffffffc);
    check_d2l(64'hc0115a11a35cb89d, 64'hfffffffffffffffc);
    check_f2d(32'hc4670b48, 64'hc08ce16900000000);
    check_f2d(32'h492e87c1, 64'h4125d0f820000000);
    check_f2d(32'hc51f44c1, 64'hc0a3e89820000000);
    check_f2d(32'hc772de28, 64'hc0ee5bc500000000);
    check_d2f(64'hc00fe03e3eb95dc3, 32'hc07f01f2);
    check_d2f(64'h3f5c219d44955234, 32'h3ae10cea);
    check_d2f(64'h3ebe87614e3522f9, 32'h35f43b0a);
    check_d2f(64'hc0ffe3f613510e0a, 32'hc7ff1fb1);
    if (fails == 0) $display("SMOKE PASS");
    else $display("SMOKE FAIL (%0d)", fails);
    $finish;
  end
endmodule
